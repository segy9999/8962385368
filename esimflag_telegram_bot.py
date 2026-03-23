"""
Telegram bot for eSIM Flag generator.
Commands: /start, /get_esim
"""
import io
import os
import threading
import re
import requests
import qrcode

# Telegram Bot token - من متغير البيئة أو الكود
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8583683888:AAF89JOVQ5xBddxuk8v2qhED6uAzjwCJFj4")
API_BASE = f"https://api.telegram.org/bot{BOT_TOKEN}"
TG_TIMEOUT = 90

# Conversation state: chat_id -> {step, country}
user_state = {}


def tg_get(method, **kwargs):
    r = requests.get(f"{API_BASE}/{method}", timeout=TG_TIMEOUT, **kwargs)
    return r.json() if r.ok else {}


def tg_post(method, **kwargs):
    r = requests.post(f"{API_BASE}/{method}", timeout=TG_TIMEOUT, **kwargs)
    return r.json() if r.ok else {}


def send(chat_id, text, parse_mode="HTML"):
    try:
        return tg_post("sendMessage", json={"chat_id": chat_id, "text": text, "parse_mode": parse_mode})
    except requests.exceptions.Timeout:
        pass
    except Exception:
        pass


def send_photo(chat_id, photo_bytes, caption=""):
    """Send photo (e.g. QR code) to chat"""
    try:
        return tg_post(
            "sendPhoto",
            data={"chat_id": chat_id, "caption": caption},
            files={"photo": ("qrcode.png", photo_bytes, "image/png")},
        )
    except requests.exceptions.Timeout:
        pass
    except Exception:
        pass


def generate_qr_code(lpa: str) -> bytes:
    """Generate QR code image bytes from LPA string"""
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(lpa)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def run_flow_and_reply(chat_id, country="egypt", quantity=1):
    import requests
    requests.packages.urllib3.disable_warnings()
    from esim_api import run_multiple_checkouts

    def progress(msg):
        pass  # لا نرسل الخطوات التفصيلية للمستخدم

    def send_one_result(result, idx, total):
        """إرسال كل شريحة فور جاهزيتها"""
        if result.get("esim"):
            r = result["esim"]
            lpa = r.get("lpa", "")
            iccid = r.get("iccid", "")
            smdp = r.get("smdp_address", "")
            act = r.get("activation_code", "")
            email = result.get("email", "")

            if lpa:
                qr_bytes = generate_qr_code(lpa)
                cap = f"📱 شريحة {idx}/{total} - امسح الـ QR لإعداد الـ eSIM"
                send_photo(chat_id, qr_bytes, caption=cap)

            msg = (
                f"✅ <b>eSIM {idx}/{total} جاهز</b>\n\n"
                f"<b>LPA (Android):</b>\n<code>{lpa}</code>\n\n"
                f"<b>ICCID:</b> <code>{iccid}</code>\n\n"
                f"<b>SM-DP+:</b> <code>{smdp}</code>\n\n"
                f"<b>Activation Code:</b> <code>{act}</code>\n\n"
                f"📧 {email}"
            )
            send(chat_id, msg)
        else:
            send(chat_id, f"❌ شريحة {idx}: تم الدفع ولكن لم يتم العثور على بريد eSIM.\n📧 {result.get('email', '')}")

    country_name = "مصر 🇪🇬" if country == "egypt" else "عمان 🇴🇲"
    send(chat_id, f"🔄 جاري توليد {quantity} شريحة لـ {country_name}... كل شريحة تجيك لما تخلص.")
    try:
        run_multiple_checkouts(
            country=country,
            quantity=quantity,
            progress_callback=progress,
            on_each_complete=send_one_result,
        )
        send(chat_id, "✅ اكتمل الطلب.")
    except Exception as e:
        send(chat_id, f"❌ خطأ:\n{str(e)}")


def parse_country(text):
    """Parse مصر/egypt/عمان/oman -> egypt or oman"""
    t = text.lower().strip()
    if t in ("مصر", "egypt", "1"):
        return "egypt"
    if t in ("عمان", "oman", "2"):
        return "oman"
    return None


def parse_quantity(text):
    """Parse 1-5 from user input"""
    m = re.match(r"^(\d+)$", text.strip())
    if m:
        n = int(m.group(1))
        if 1 <= n <= 5:
            return n
    return None


def main():
    offset = 0
    while True:
        try:
            data = tg_get("getUpdates", params={"offset": offset, "timeout": 25})
            if not data.get("ok"):
                continue
            for u in data.get("result", []):
                offset = u["update_id"] + 1
                msg = u.get("message") or u.get("edited_message")
                if not msg:
                    continue
                chat_id = msg["chat"]["id"]
                text = (msg.get("text") or "").strip()

                if text == "/start":
                    send(
                        chat_id,
                        "مرحباً 👋\n"
                        "استخدم /get_esim لتوليد eSIM مجاني من eSimFLAG (كوبون FREE2).\n"
                        "سيُطلب منك اختيار الدولة وعدد الشرائح.",
                    )
                    user_state.pop(chat_id, None)
                    continue

                if text == "/cancel":
                    user_state.pop(chat_id, None)
                    send(chat_id, "تم الإلغاء.")
                    continue

                state = user_state.get(chat_id)

                if text == "/get_esim" or (state and text):
                    if text == "/get_esim":
                        user_state[chat_id] = {"step": "country"}
                        send(chat_id, "🌍 اختر الدولة:\n\n1️⃣ مصر\n2️⃣ عمان\n\nاكتب 1 أو 2 أو اسم الدولة")
                        continue

                    if state and state.get("step") == "country":
                        country = parse_country(text)
                        if country:
                            user_state[chat_id] = {"step": "quantity", "country": country}
                            send(chat_id, "🔢 كم شريحة تريد؟ (1 إلى 5)\n\nاكتب رقم")
                        else:
                            send(chat_id, "❌ اختر الدولة: اكتب 1 (مصر) أو 2 (عمان)")
                        continue

                    if state and state.get("step") == "quantity":
                        qty = parse_quantity(text)
                        if qty:
                            country = state["country"]
                            user_state.pop(chat_id, None)
                            t = threading.Thread(target=run_flow_and_reply, args=(chat_id, country, qty))
                            t.daemon = True
                            t.start()
                        else:
                            send(chat_id, "❌ اكتب رقم من 1 إلى 5")
                        continue
        except Exception as e:
            print(f"Bot error: {e}")
            import time
            time.sleep(5)


if __name__ == "__main__":
    main()
