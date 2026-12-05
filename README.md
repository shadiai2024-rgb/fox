# ربات تلگرام آکادمی احسان توکلی

دستور `/start` پیام خوش‌آمدگویی و منوی دوره‌ها، منابع آموزشی، درباره آکادمی و پشتیبانی را باز می‌کند.

در Render یک **Web Service** با شاخهٔ `main` و محیط Python بسازید.

- Build Command: `pip install -r requirements.txt`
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

## ثبت‌نام و مدیریت

برای سرویس موجود Render، دیسک دائمی را در /var/data متصل کنید. مسیر پیش‌فرض SQLite برابر /var/data/fox.sqlite3 است. Build Command را به `pip install -r requirements.txt` تغییر دهید. نام کاربری پنل `admin` است. یک رمز قوی و اختصاصی در متغیر محرمانهٔ `ADMIN_PASSWORD` بگذارید و پنل را با HTTPS در مسیر `/admin` باز کنید. تا تنظیم رمز، پنل و خروجی اکسل بسته‌اند. متن گزینه‌های دوره، سطح تجربه و موضوع پشتیبانی در content/choices.json قرار دارد. جدول و خروجی‌ها آخرین انتخاب هر کاربر را نمایش می‌دهند.

برای Web Service رایگان، به جای دیسک، PostgreSQL را با متغیر محرمانهٔ DATABASE_URL متصل کنید. این اتصال برای ربات و پنل مشترک است. تغییر از SQLite به PostgreSQL داده‌های قبلی را خودکار کپی نمی‌کند.
