# ربات تلگرام آکادمی احسان توکلی

دستور `/start` پیام خوش‌آمدگویی و منوی دوره‌ها، منابع آموزشی، درباره آکادمی و پشتیبانی را باز می‌کند.

در Render یک **Web Service** با شاخهٔ `main` و محیط Python بسازید.

- Build Command: `python3 -m py_compile bot.py`
- Start Command: `python3 bot.py`
- Health Check Path: `/health`
- Environment Variables: مقدار `BOT_TOKEN` را از BotFather وارد کنید.

## ویرایش منو

هر فایل در پوشهٔ `content/` عنوان دکمه را در خط اول و متن پاسخ را در خطوط بعد دارد.

| بخش | فایل |
|---|---|
| دوره‌ها | `content/courses.txt` |
| منابع آموزشی | `content/resources.txt` |
| درباره آکادمی | `content/about.txt` |
| پشتیبانی | `content/support.txt` |

برای اعمال تغییر، فایل همان بخش را در GitHub ذخیره کنید و نسخهٔ جدید را Deploy کنید. اگر عنوان دکمه را عوض کردید، برای دیدن کیبورد تازه دوباره `/menu` را بزنید.
