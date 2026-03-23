"""
تشغيل البوت كـ Web Service على Render (مجاني)
- Flask للـ health check
- البوت يعمل في الخلفية
"""
import os
import threading
from flask import Flask

app = Flask(__name__)


@app.route("/")
def health():
    return "eSIM Bot OK", 200


def run_bot():
    from esimflag_telegram_bot import main
    main()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    t = threading.Thread(target=run_bot, daemon=True)
    t.start()
    app.run(host="0.0.0.0", port=port)
