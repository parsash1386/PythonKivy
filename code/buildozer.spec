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

# نسخه‌ی پایدار python-for-android (پایتون ۳٫۱۱ و NDK 25b)؛
# نسخه‌ی پیش‌فرض جدید با پایتون ۳٫۱۴ در مرحله‌ی pip خطا می‌دهد
p4a.branch = v2024.01.21

[buildozer]

# ۲ = نمایش همه‌ی پیام‌ها هنگام ساخت (برای خطایابی)
log_level = 2
warn_on_root = 1
