# تشغيل البوت على Render (بدون Google Cloud)

**لا تحتاج Google Cloud Console** — نستخدم Gmail App Password العادي.

---

## خطوة 1: Gmail App Password

1. ادخل [myaccount.google.com](https://myaccount.google.com)
2. **Security** → **2-Step Verification** (فعّلها إن لم تكن مفعّلة)
3. **App passwords** → اختر **Mail** و **Other** → سمّه "eSIM Bot"
4. انسخ الـ **كود 16 حرف** (مثل: abcd efgh ijkl mnop) — **بدون مسافات**

---

## خطوة 2: إنشاء حساب Render

1. ادخل [render.com](https://render.com)
2. سجّل دخول بـ **GitHub** (أنشئ حساب إن لم يكن لديك)
3. **Dashboard** → **New** → **Web Service**

---

## خطوة 3: رفع المشروع على GitHub

1. أنشئ **Repository** جديد على GitHub (Public)
2. ارفع الملفات: `app.py`, `esim_api.py`, `esimflag_telegram_bot.py`, `requirements.txt`, `Procfile`
3. أو استخدم Git:

```bash
cd EsimFlag
git init
git add app.py esim_api.py esimflag_telegram_bot.py requirements.txt Procfile
git commit -m "eSIM Bot"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git push -u origin main
```

---

## خطوة 4: ربط Render بالمشروع

1. في Render: **New** → **Web Service**
2. **Connect Repository** → اختر المشروع من GitHub
3. **Build Command:** `pip install -r requirements.txt`
4. **Start Command:** `python app.py` (يُملأ تلقائياً من Procfile)

---

## خطوة 5: إضافة Environment Variables

في Render → **Environment** → **Add Environment Variable** أضف:

| المفتاح | القيمة |
|---------|--------|
| `BOT_TOKEN` | توكن البوت من @BotFather |
| `GMAIL_BASE` | knowroaming363 |
| `IMAP_EMAIL` | knowroaming363@gmail.com |
| `IMAP_PASSWORD` | كود الـ App Password (16 حرف بدون مسافات) |

**ملاحظة:** `BEARER_TOKEN` يُجلب تلقائياً من eSimFLAG — لا تحتاج إضافته.

---

## خطوة 6: Deploy

اضغط **Create Web Service** — سينشر المشروع ويعمل البوت 24/7.

---

## ملاحظات

- **Render Free** يعطي 750 ساعة شهرياً — يكفي لتشغيل البوت 24/7
- البوت ينام بعد ~15 دقيقة بدون نشاط — أول رسالة بعدها قد تتأخر ثوانٍ
- **Gmail App Password** أسهل من Gmail API — **ما تحتاج Google Cloud Console**
