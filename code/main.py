# -*- coding: utf-8 -*-
"""
شروع‌کننده‌ی برنامه‌ی لنزیاب.

کد اصلی برنامه در lenzyab.py است. این فایل فقط آن را اجرا می‌کند و اگر هنگام
اجرا خطایی رخ دهد، به جای بسته شدن ناگهانی برنامه، متن خطا را روی صفحه نشان
می‌دهد و در فایل crash.txt هم ذخیره می‌کند (برای خطایابی روی گوشی بدون کابل).
"""
import os
import traceback

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CRASH_FILE = os.path.join(BASE_DIR, "crash.txt")


def save_crash(text):
    print(text)                       # روی اندروید در logcat هم دیده می‌شود
    try:
        with open(CRASH_FILE, "w", encoding="utf-8") as f:
            f.write(text)
    except OSError:
        pass


def error_view(text):
    """یک کادر متنی فقط‌خواندنی که متن خطا را نشان می‌دهد (قابل انتخاب و کپی)."""
    from kivy.metrics import sp
    from kivy.uix.textinput import TextInput
    return TextInput(text=text, readonly=True, font_size=sp(12),
                     background_color=(0.08, 0.09, 0.12, 1),
                     foreground_color=(1, 0.85, 0.85, 1))


def install_runtime_handler():
    """خطاهای بعد از باز شدن برنامه را هم به جای بسته شدن، در یک پنجره نشان می‌دهد."""
    from kivy.base import ExceptionHandler, ExceptionManager

    class ShowErrorHandler(ExceptionHandler):
        busy = False

        def handle_exception(self, inst):
            text = "Lenzyab error:\n\n" + traceback.format_exc()
            save_crash(text)
            if ShowErrorHandler.busy:
                return ExceptionManager.RAISE
            ShowErrorHandler.busy = True
            try:
                from kivy.uix.popup import Popup
                Popup(title="Error", content=error_view(text), size_hint=(0.95, 0.85)).open()
            except Exception:
                return ExceptionManager.RAISE
            finally:
                ShowErrorHandler.busy = False
            return ExceptionManager.PASS

    ExceptionManager.add_handler(ShowErrorHandler())


def run():
    install_runtime_handler()
    from lenzyab import LenzyabApp
    LenzyabApp().run()


if __name__ == "__main__":
    try:
        run()
    except Exception:
        message = "Lenzyab crashed while starting:\n\n" + traceback.format_exc()
        save_crash(message)
        from kivy.app import App

        class CrashApp(App):
            title = "Lenzyab - error"

            def build(self):
                return error_view(message)

        CrashApp().run()
