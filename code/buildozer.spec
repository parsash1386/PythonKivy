[app]

# نام برنامه روی گوشی
title = Lenzyab

# نام بسته و دامنه (شناسه‌ی نهایی: org.daneshgah.lenzyab)
package.name = lenzyab
package.domain = org.daneshgah

# فایل‌هایی که داخل APK قرار می‌گیرند (فونت‌های فارسی هم لازم است)
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,ttf

version = 1.0

# کتابخانه‌ها (اسلاید ۸ ارائه)
# python-bidi از نسخه‌ی ۰٫۵ به بعد با Rust نوشته شده و روی اندروید ساخته نمی‌شود،
# برای همین نسخه‌ی ۰٫۴٫۲ را که پایتون خالص است انتخاب کرده‌ایم (به six نیاز دارد).
requirements = python3,kivy==2.3.1,plyer,pyjnius,android,arabic-reshaper,python-bidi==0.4.2,six

orientation = portrait
fullscreen = 0

# مجوزها: دوربین، موقعیت دقیق و تقریبی، لرزش
android.permissions = CAMERA, ACCESS_FINE_LOCATION, ACCESS_COARSE_LOCATION, VIBRATE

android.api = 33
android.minapi = 21
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

# شاخه‌ی develop از python-for-android: آخرین نسخه‌ی منتشرشده (master) در مرحله‌ی
# pip خطا می‌دهد (issue 3411) و رفعش فعلاً فقط در develop است. develop با NDK 28
# کتابخانه‌ها را برای گوشی‌های جدید (صفحه‌ی حافظه‌ی ۱۶ کیلوبایتی) هم درست می‌سازد.
p4a.branch = develop

[buildozer]

# ۲ = نمایش همه‌ی پیام‌ها هنگام ساخت (برای خطایابی)
log_level = 2
warn_on_root = 1
