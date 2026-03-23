"""
eSIM Flag API - Python script converted from curl commands
Full checkout flow: Create cart → Add product → Apply voucher → Validate → Payment → Fetch eSIM from email
"""

import os
import requests
import uuid
import json
import imaplib
import email
import re
import time
import random
import string

BASE_URL = "https://api.esimflag.com"
WEB_URL = "https://www.esimflag.com"
# من متغير البيئة أو يُجلب تلقائياً من eSimFLAG
BEARER_TOKEN = os.environ.get("BEARER_TOKEN", "")

# Gmail: من متغيرات البيئة أو القيم الافتراضية
GMAIL_BASE = os.environ.get("GMAIL_BASE", "knowroaming363")
IMAP_HOST = os.environ.get("IMAP_HOST", "imap.gmail.com")
IMAP_PORT = int(os.environ.get("IMAP_PORT", "993"))
IMAP_EMAIL = os.environ.get("IMAP_EMAIL", "knowroaming363@gmail.com")
IMAP_PASSWORD = os.environ.get("IMAP_PASSWORD", "jicsfapkwiddvyvg")
IMAP_WAIT_SECONDS = int(os.environ.get("IMAP_WAIT_SECONDS", "60"))
IMAP_CHECK_INTERVAL = int(os.environ.get("IMAP_CHECK_INTERVAL", "3"))
IMAP_MAX_CHECKS = int(os.environ.get("IMAP_MAX_CHECKS", "24"))

# Countries: product_code, package_template_id
COUNTRIES = {
    "egypt": {"product_code": "esim-egypt", "package_template_id": "20902535"},
    "oman": {"product_code": "esim-oman", "package_template_id": "20902562"},
}

# Common headers for API requests
_cached_token = None

def _get_bearer_token():
    """استخدام التوكن من البيئة أو جلبه تلقائياً من eSimFLAG"""
    global _cached_token
    if BEARER_TOKEN:
        return BEARER_TOKEN
    if _cached_token:
        return _cached_token
    try:
        r = requests.get(
            f"{WEB_URL}/authorizationserver/oauth/token",
            headers={
                "Host": "www.esimflag.com",
                "Accept": "application/json, text/plain, */*",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/145.0.0.0",
                "Referer": "https://www.esimflag.com/en/",
            },
            cookies={"language": "en", "currency": "USD"},
            verify=False,
            timeout=15,
        )
        data = r.json() if r.ok else {}
        tok = data.get("access_token")
        if tok:
            _cached_token = tok
            return tok
    except Exception:
        pass
    return ""

def get_headers():
    token = _get_bearer_token()
    return {
        "Host": "api.esimflag.com",
        "Authorization": f"Bearer {token}",
        "Accept-Language": "en-US,en;q=0.9",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://www.esimflag.com",
        "Sec-Fetch-Site": "same-site",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Dest": "empty",
        "Referer": "https://www.esimflag.com/",
        "X-Correlator": f"test-gecomm-{uuid.uuid4().hex[:7]}",
    }


def _safe_json(response):
    """Parse JSON response, return dict or empty dict if response is empty/invalid"""
    if not response.text or not response.text.strip():
        return {"status_code": response.status_code}
    try:
        return response.json()
    except json.JSONDecodeError:
        return {"status_code": response.status_code, "raw": response.text[:200]}


def create_cart():
    """1. Create new cart"""
    response = requests.post(
        f"{BASE_URL}/occ/v2/esimflag/users/anonymous/carts",
        params={"lang": "en", "curr": "USD"},
        headers={**get_headers(), "Content-Length": "0"},
        verify=False,
    )
    return _safe_json(response)


def add_to_cart(cart_guid, iccid="##", package_id="##", country="egypt"):
    """2. Add eSIM product to cart. country: egypt | oman"""
    cfg = COUNTRIES.get(country, COUNTRIES["egypt"])
    payload = {
        "product": {"code": cfg["product_code"]},
        "action": "ADD",
        "quantity": 1,
        "subscribedProduct": {
            "characteristic": [
                {"name": "iccid", "value": iccid},
                {"name": "package_template_id", "value": cfg["package_template_id"]},
                {"name": "package_id", "value": package_id},
            ]
        },
        "processType": {"id": "PAYNOW"},
        "subscriptionTerm": {"termOfServiceNumber": 1, "id": "1_day"},
    }
    response = requests.post(
        f"{BASE_URL}/occ/v2/esimflag/users/anonymous/carts/{cart_guid}/entries",
        params={"lang": "en", "curr": "USD"},
        headers={**get_headers(), "Content-Type": "application/json"},
        json=payload,
        verify=False,
    )
    return _safe_json(response)


def apply_voucher(cart_guid, voucher_id="FREE2"):
    """3. Apply voucher to cart"""
    payload = {"voucherId": voucher_id}
    response = requests.post(
        f"{BASE_URL}/occ/v2/esimflag/users/anonymous/carts/{cart_guid}/applyVoucher",
        params={"lang": "en", "curr": "USD", "fields": "FULL"},
        headers={**get_headers(), "Content-Type": "application/json"},
        json=payload,
        verify=False,
    )
    return _safe_json(response)


def validate_cart(cart_guid):
    """4. Validate cart before payment"""
    response = requests.post(
        f"{BASE_URL}/occ/v2/esimflag/users/anonymous/carts/{cart_guid}/validate",
        headers=get_headers(),
        verify=False,
    )
    return _safe_json(response)


def process_payment(cart_guid):
    """5. Process payment (NO_PLATFORM_FREE_FLOW for free orders)"""
    payload = {
        "paymentModeCode": "NO_PLATFORM_FREE_FLOW",
        "placeOrderWhenPaid": True,
        "paymentResultCallbackUrl": "https://www.esimflag.com/en/checkout",
    }
    response = requests.post(
        f"{BASE_URL}/occ/v2/esimflag/users/anonymous/carts/{cart_guid}/payment",
        params={"curr": "USD", "lang": "en"},
        headers={**get_headers(), "Content-Type": "application/json"},
        json=payload,
        verify=False,
    )
    return _safe_json(response)


def set_email(cart_guid, email):
    """6. Set email for order (PUT request)"""
    payload = {"email": email}
    response = requests.put(
        f"{BASE_URL}/occ/v2/esimflag/users/anonymous/carts/{cart_guid}/setEmail",
        params={"lang": "en", "curr": "USD"},
        headers={**get_headers(), "Content-Type": "application/json"},
        json=payload,
        verify=False,
    )
    return _safe_json(response)


def delete_cart(cart_guid):
    """7. Delete cart"""
    response = requests.delete(
        f"{BASE_URL}/occ/v2/esimflag/users/anonymous/carts/{cart_guid}",
        headers=get_headers(),
        verify=False,
    )
    return response


def get_oauth_token():
    """8. Get OAuth Bearer token (from www.esimflag.com)"""
    response = requests.get(
        f"{WEB_URL}/authorizationserver/oauth/token",
        headers={
            "Host": "www.esimflag.com",
            "Accept": "application/json, text/plain, */*",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36",
            "Referer": "https://www.esimflag.com/en/",
        },
        cookies={"language": "en", "currency": "USD"},
        verify=False,
    )
    return _safe_json(response)


def generate_unique_email():
    """Generate unique Gmail alias: base+random@gmail.com"""
    suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=10))
    return f"{GMAIL_BASE}+{suffix}@gmail.com"


def _parse_esim_from_body(body: str) -> dict:
    """Parse eSIM details from email body (plain or HTML)"""
    result = {}
    # Flexible: label may be followed by : or whitespace, then value
    sp = r"[\s:]*"

    # ICCID: 8910300000053346828
    m = re.search(r"ICCID" + sp + r"(\d{15,20})", body, re.I)
    if m:
        result["iccid"] = m.group(1).strip()

    # SM-DP+ ADDRESS / consumer.e-sim.global (may have newlines/tags between)
    m = re.search(r"SM-DP\+?\s*ADDRESS[\s\S]{0,50}?([a-z0-9.\-]+)", body, re.I)
    if m:
        result["smdp_address"] = m.group(1).strip()

    # ACTIVATION CODE / TN202512181327110E801FCF
    m = re.search(r"ACTIVATION\s*CODE[\s\S]{0,50}?([A-Z0-9]{15,30})", body, re.I)
    if m:
        result["activation_code"] = m.group(1).strip()

    # LPA:1$consumer.e-sim.global$TN202512181327110E801FCF
    m = re.search(r"LPA:([^<\s\"'\n]+)", body)
    if m:
        result["lpa"] = "LPA:" + m.group(1).strip().rstrip("\\")

    return result


def _email_matches_recipient(msg, recipient_email: str) -> bool:
    """Check if email was sent TO our recipient (handles +alias and various header formats)"""
    for header in ("To", "Delivered-To", "X-Original-To", "X-Forwarded-To"):
        val = msg.get(header, "")
        if not val:
            continue
        # Parse email addresses from header (may be "Name <addr>" or just "addr")
        addrs = email.utils.getaddresses([val])
        for _, addr in addrs:
            if addr.lower().strip() == recipient_email.lower():
                return True
    return False


def fetch_esim_from_inbox(recipient_email: str, progress_callback=None) -> dict | None:
    """
    Fetch eSIM details from Gmail inbox for the specific recipient address.
    Searches by FROM then filters by To header (more reliable for Gmail +alias).
    """
    def _log(msg):
        if progress_callback:
            progress_callback(msg)
        print(msg)

    _log(f"   Waiting {IMAP_WAIT_SECONDS}s for email...")
    time.sleep(IMAP_WAIT_SECONDS)
    _log(f"   Checking inbox for {recipient_email}...")

    for attempt in range(IMAP_MAX_CHECKS):
        try:
            mail = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT)
            mail.login(IMAP_EMAIL, IMAP_PASSWORD)
            mail.select("INBOX")

            # Search for INSTALLATION email (has ICCID/QR) - NOT the receipt "Your eSIM is ready"
            # Receipt subject: "Your eSIM is ready" | Installation: "Install your eSIM... QR code"
            status, msgnums = mail.search(
                None,
                'FROM "no-reply@support.esimflag.com" SUBJECT "Install"',
            )
            if status != "OK":
                mail.logout()
                time.sleep(IMAP_CHECK_INTERVAL)
                continue

            msg_ids = msgnums[0].split()
            if not msg_ids:
                if attempt < IMAP_MAX_CHECKS - 1:
                    _log(f"   No email yet (attempt {attempt + 1}/{IMAP_MAX_CHECKS})...")
                    mail.logout()
                    time.sleep(IMAP_CHECK_INTERVAL)
                    continue
                mail.logout()
                return None

            # Iterate from newest to oldest, find first that matches our recipient
            for mid in reversed(msg_ids):
                status, msg_data = mail.fetch(mid, "(RFC822)")
                if status != "OK" or not msg_data:
                    continue

                raw = msg_data[0][1]
                msg = email.message_from_bytes(raw)
                if not _email_matches_recipient(msg, recipient_email):
                    continue  # skip - not our email

                body = ""
                if msg.is_multipart():
                    for part in msg.walk():
                        if part.get_content_type() == "text/plain":
                            payload = part.get_payload(decode=True)
                            if payload:
                                body += payload.decode(errors="ignore")
                        elif part.get_content_type() == "text/html":
                            payload = part.get_payload(decode=True)
                            if payload and not body:
                                body += payload.decode(errors="ignore")
                else:
                    payload = msg.get_payload(decode=True)
                    if payload:
                        body = payload.decode(errors="ignore")

                parsed = _parse_esim_from_body(body)
                if parsed:
                    mail.logout()
                    return parsed

            mail.logout()
            # Found emails from eSimFLAG but none matched our recipient - wait and retry
            if attempt < IMAP_MAX_CHECKS - 1:
                time.sleep(IMAP_CHECK_INTERVAL)

        except Exception as e:
            _log(f"   IMAP attempt {attempt + 1} error: {e}")
            try:
                mail.logout()
            except Exception:
                pass

        time.sleep(IMAP_CHECK_INTERVAL)

    return None


def run_full_checkout(iccid="##", package_id="##", email=None, country="egypt", progress_callback=None):
    """Run complete checkout flow + fetch eSIM from email.
    country: egypt | oman
    progress_callback(msg) is called with status messages (for Telegram bot, etc.)
    """
    def prog(msg):
        if progress_callback:
            progress_callback(msg)
        print(msg)

    # Step 0: Generate unique email if not provided
    if not email:
        email = generate_unique_email()
        prog(f"0. Generated unique email: {email}")
    else:
        prog(f"0. Using email: {email}")

    prog("1. Creating cart...")
    cart = create_cart()
    cart_guid = cart.get("guid")
    if not cart_guid:
        raise ValueError(f"Failed to create cart: {cart}")
    prog(f"   Cart created: {cart_guid}")

    prog("2. Adding product to cart...")
    add_to_cart(cart_guid, iccid, package_id, country=country)
    prog("   Product added")

    prog("3. Applying voucher...")
    apply_voucher(cart_guid)
    prog("   Voucher applied")

    prog("4. Setting email...")
    set_email(cart_guid, email)
    prog(f"   Email set: {email}")

    prog("5. Validating cart...")
    validate_cart(cart_guid)
    prog("   Cart validated")

    prog("6. Processing payment...")
    payment = process_payment(cart_guid)
    prog(f"   Payment: {json.dumps(payment, indent=2)}")

    # Step 7: Fetch eSIM from inbox (TO this specific email only)
    prog("7. Fetching eSIM from email (wait 1 min)...")
    esim = fetch_esim_from_inbox(email, progress_callback=progress_callback)
    if esim:
        print("   eSIM details:")
        for k, v in esim.items():
            print(f"      {k}: {v}")
        return {"payment": payment, "esim": esim, "email": email}
    else:
        print("   Could not find eSIM email for this address.")
        return {"payment": payment, "esim": None, "email": email}


def run_multiple_checkouts(country="egypt", quantity=1, progress_callback=None, on_each_complete=None):
    """
    Run checkout flow N times. Returns list of results.
    on_each_complete(result, idx, total) is called immediately when each eSIM is ready.
    """
    results = []
    for i in range(quantity):
        # فاصل بين الطلبات المتعددة لتجنب تداخل الإيميلات
        if i > 0:
            time.sleep(15)
        def make_progress(idx, total):
            if not progress_callback:
                return None
            def inner(msg):
                progress_callback(f"📱 شريحة {idx}/{total}: {msg}")
            return inner

        cb = make_progress(i + 1, quantity) if quantity > 1 else progress_callback
        r = run_full_checkout(iccid="##", package_id="##", country=country, progress_callback=cb)
        results.append(r)
        if on_each_complete:
            on_each_complete(r, i + 1, quantity)
    return results


if __name__ == "__main__":
    # Suppress SSL warnings for development
    requests.packages.urllib3.disable_warnings()

    # Example: Get OAuth token first if needed
    # token_response = get_oauth_token()
    # BEARER_TOKEN = token_response.get("access_token")

    # Run full checkout (generates unique email automatically)
    result = run_full_checkout(iccid="##", package_id="##")
    if result.get("esim"):
        print("\n--- eSIM ready ---")
        print(json.dumps(result["esim"], indent=2))
