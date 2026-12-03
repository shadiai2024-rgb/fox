# ربات هشدار طلا و دلار

ربات قیمت فروش دلار آزاد و هر گرم طلای ۱۸ عیار را از WebSocket بروکر رادار می‌گیرد. وقتی میانهٔ بازه نسبت به شروع اجرا یا آخرین هشدار همان نماد دست‌کم ۱٪ تغییر کند، بازهٔ فروش را به تومان در تلگرام می‌فرستد. آستانه با `ALERT_PERCENT` قابل تنظیم است.

## اجرا

به Python 3.10 یا جدیدتر، کلید فید نرخ‌های ایران بروکر رادار و توکن BotFather نیاز دارید. در چت خصوصی ابتدا به ربات پیام بدهید. برای کانال، ربات را با مجوز ارسال پیام ادمین کنید.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
read -rs -p 'Broker Radar key: ' BROKER_RADAR_KEY; echo
read -rs -p 'Telegram bot token: ' TELEGRAM_BOT_TOKEN; echo
read -r -p 'Telegram chat ID or @channel: ' TELEGRAM_CHAT_ID
export BROKER_RADAR_KEY TELEGRAM_BOT_TOKEN TELEGRAM_CHAT_ID
export ALERT_PERCENT=1
python bot.py
```

برای اجرای دائمی همین فرمان را روی میزبان همیشه‌روشن با مدیریت فرایند اجرا کنید و متغیرها را در تنظیمات محرمانهٔ میزبان بگذارید. اگر فید طلای ۱۸ عیار را با نام متفاوتی معرفی کند، نماد آن را در `GOLD_SYMBOL` بگذارید. ربات برای هر نماد ابتدا قیمت مبنا ثبت می‌کند. پس از راه‌اندازی مجدد فرایند، مبنا دوباره از اولین قیمت معتبر گرفته می‌شود.

برای بررسی فید و متن هشدار با کلید بروکر رادار، `DRY_RUN=1 python bot.py` را اجرا کنید. در این حالت هشدارها در ترمینال چاپ می‌شوند و تنظیمات تلگرام لازم نیست.
