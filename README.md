# پرسش از استاد

سامانه تیکتی دانشجو و استاد (Django). دانشجو تیکت می‌سازد، استاد پاسخ می‌دهد و گفتگو بدون بسته‌شدن ادامه پیدا می‌کند.

## امکانات
- ثبت‌نام جدا برای دانشجو (شماره دانشجویی اختیاری) و استاد (فعال‌سازی با تأیید مدیر)
- ایمیل داخلی یکتا برای هر کاربر (`username@ostadyar.local`)
- تیکت با دسته‌بندی و پیوست (حداکثر ۵ مگابایت)، گفتگوی بی‌پایان، شروع گفتگو توسط استاد
- صندوق شبیه Gmail: نخوانده، ستاره، آرشیو، جستجو، فیلتر دسته و وضعیت؛ گروه‌بندی بر اساس دسته در صندوق استاد
- حذف تیکت فقط برای خود کاربر
- تنظیمات اعلان و اعلان ویندوز (Web Push)، فقط وقتی کاربر در سایت نیست
- محدودیت تلاش ورود، پیوست خصوصی، تاریخ شمسی

## اجرای محلی
    python -m venv .venv
    .venv\Scripts\activate            (مک/لینوکس: source .venv/bin/activate)
    pip install -r requirements.txt
    copy .env.example .env            (مک/لینوکس: cp)
    python manage.py migrate
    python manage.py createsuperuser
    python manage.py runserver

در `.env` مقدار `DEBUG=True` را بگذار. برای اعلان: `python gen_vapid.py` و کپی دو خط خروجی در `.env`.

## داده نمونه
    python manage.py seed_big            # ۲۰ استاد، ۲۰۰ دانشجو، ۲۰ دسته، ۱۵۰۰ پیام (رمز: demo12345)
    python manage.py seed_big --clear    # پاک‌کردن همین داده‌ها
    python manage.py shell < seed_demo.py   # یک مجموعه کوچک‌تر (prof1, stu1, ...)

## تست
    python manage.py test tickets

## استقرار روی سرور
راهنمای کامل در `deploy/DEPLOY.md` است (gunicorn + nginx + HTTPS + پشتیبان‌گیری).

## ساختار
    config/     تنظیمات و آدرس‌ها
    accounts/   کاربر، ثبت‌نام، ورود، تنظیمات
    tickets/    تیکت، پیام، دسته‌بندی، اعلان
    templates/  static/  deploy/
