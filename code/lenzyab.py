# -*- coding: utf-8 -*-
"""
لنزیاب — یک اپلیکیشن دوربین ساده با Kivy که موقعیت GPS کاربر را هم می‌گیرد.

قابلیت‌ها:
    - پیش‌نمایش زنده‌ی دوربین (ویجت Camera)
    - گرفتن عکس با export_to_png و انیمیشن فلش
    - جابه‌جایی دوربین جلو و عقب
    - شش فیلتر رنگی (با EffectWidget)
    - تایمر عکس (خاموش / ۳ / ۱۰ ثانیه)
    - خطوط راهنمای یک‌سوم و چرخش پیش‌نمایش
    - گرفتن موقعیت GPS با Plyer و مهر زدن مکان و زمان روی عکس
    - گالری عکس‌ها، نمایش عکس، دیدن مکان روی نقشه و حذف

روی کامپیوتر اگر دوربین یا GPS نباشد، برنامه به «حالت نمایشی» می‌رود
تا همه‌ی بخش‌ها قابل تست باشند (نکته‌ی اسلاید ۲۱ ارائه).
"""

import json
import math
import os
import random
import webbrowser
from datetime import datetime

import arabic_reshaper
from bidi.algorithm import get_display

from kivy.app import App
from kivy.animation import Animation
from kivy.clock import Clock, mainthread
from kivy.core.image import Image as CoreImage
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.graphics import (Color, Ellipse, Line, Mesh, PopMatrix, PushMatrix, Rectangle,
                           Rotate, RoundedRectangle)
from kivy.graphics.texture import Texture
from kivy.metrics import dp, sp
from kivy.properties import NumericProperty
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.camera import Camera
from kivy.uix.effectwidget import (EffectBase, EffectWidget, InvertEffect, MonochromeEffect,
                                   PixelateEffect)
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.relativelayout import RelativeLayout
from kivy.uix.screenmanager import FadeTransition, Screen, ScreenManager
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
from kivy.utils import platform

# Plyer روی همه‌ی سیستم‌ها نصب نیست؛ اگر نبود برنامه با حالت نمایشی کار می‌کند
try:
    from plyer import gps
except ImportError:
    gps = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

LabelBase.register(
    name="Vazir",
    fn_regular=os.path.join(BASE_DIR, "fonts", "Vazir.ttf"),
    fn_bold=os.path.join(BASE_DIR, "fonts", "Vazir-Bold.ttf"),
)

# =========================================================
# رنگ‌ها (هماهنگ با رنگ‌های اسلایدهای ارائه)
# =========================================================
BG = (0.04, 0.06, 0.09, 1)
PANEL = (0.09, 0.12, 0.17, 0.92)
PANEL_LIGHT = (0.14, 0.18, 0.25, 1)
BLUE = (0.31, 0.55, 1.0, 1)
TEAL = (0.18, 0.83, 0.75, 1)
YELLOW = (0.98, 0.75, 0.14, 1)
RED = (0.97, 0.33, 0.36, 1)
TEXT = (0.94, 0.96, 0.98, 1)
MUTED = (0.58, 0.64, 0.74, 1)

Window.clearcolor = BG
if platform not in ("android", "ios"):
    Window.size = (420, 780)

# مرکز موقعیت نمایشی (میدان آزادی تهران) برای وقتی که GPS در دسترس نیست
DEMO_CENTER = (35.69970, 51.33800)


# =========================================================
# توابع کمکی
# =========================================================
def fa(text):
    """متن فارسی را برای نمایش درست در Kivy آماده می‌کند (هر خط جدا)."""
    return "\n".join(get_display(arabic_reshaper.reshape(line)) for line in str(text).split("\n"))


def fa_num(value):
    """ارقام انگلیسی را به فارسی تبدیل می‌کند."""
    return str(value).translate(str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫"))


def to_jalali(gy, gm, gd):
    """تبدیل تاریخ میلادی به شمسی."""
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = (355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100
            + (gy2 + 399) // 400 + gd + g_d_m[gm - 1])
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm, jd = 1 + days // 31, 1 + days % 31
    else:
        jm, jd = 7 + (days - 186) // 30, 1 + (days - 186) % 30
    return jy, jm, jd


def jalali_text(dt):
    """مثلاً: ۱۴۰۵/۰۹/۱۴  ۱۸:۳۰"""
    jy, jm, jd = to_jalali(dt.year, dt.month, dt.day)
    return fa_num("%04d/%02d/%02d  %02d:%02d" % (jy, jm, jd, dt.hour, dt.minute))


def make_label(text, fs=14, color=TEXT, bold=False, halign="center", **kw):
    lbl = Label(text=fa(text), font_name="Vazir", font_size=sp(fs), color=color,
                bold=bold, halign=halign, valign="middle", **kw)
    lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
    return lbl


def square_region(texture):
    """وسط تصویر را به شکل مربع برش می‌دهد (برای عکس‌های کوچک گالری)."""
    w, h = texture.size
    s = min(w, h)
    return texture.get_region((w - s) // 2, (h - s) // 2, s, s)


def open_url(url):
    """باز کردن لینک؛ روی اندروید با Intent و روی کامپیوتر با مرورگر."""
    if platform == "android":
        try:
            from jnius import autoclass
            Intent = autoclass("android.content.Intent")
            Uri = autoclass("android.net.Uri")
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            activity.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
            return
        except Exception:
            pass
    webbrowser.open(url)


# =========================================================
# فیلترها (شیدرهای کوچک GLSL روی EffectWidget)
# =========================================================
SEPIA_GLSL = """
vec4 effect(vec4 color, sampler2D texture, vec2 tex_coords, vec2 coords)
{
    float r = dot(color.rgb, vec3(0.393, 0.769, 0.189));
    float g = dot(color.rgb, vec3(0.349, 0.686, 0.168));
    float b = dot(color.rgb, vec3(0.272, 0.534, 0.131));
    return vec4(min(r, 1.0), min(g, 1.0), min(b, 1.0), color.a);
}
"""

COOL_GLSL = """
vec4 effect(vec4 color, sampler2D texture, vec2 tex_coords, vec2 coords)
{
    return vec4(color.r * 0.8, color.g * 0.95, min(color.b * 1.25 + 0.05, 1.0), color.a);
}
"""


class SepiaEffect(EffectBase):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.glsl = SEPIA_GLSL


class CoolEffect(EffectBase):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.glsl = COOL_GLSL


# نام فیلتر، سازنده‌ی افکت‌ها
FILTERS = [
    ("عادی", lambda: []),
    ("سیاه‌وسفید", lambda: [MonochromeEffect()]),
    ("قدیمی", lambda: [SepiaEffect()]),
    ("سرد", lambda: [CoolEffect()]),
    ("نگاتیو", lambda: [InvertEffect()]),
    ("پیکسلی", lambda: [PixelateEffect(pixel_size=8)]),
]

TIMERS = [0, 3, 10]


# =========================================================
# ویجت‌های ظاهری
# =========================================================
class RoundButton(ButtonBehavior, Label):
    """دکمه‌ی گرد با متن فارسی و حالت فعال/غیرفعال."""

    def __init__(self, text="", bg=PANEL_LIGHT, active_bg=BLUE, fg=TEXT,
                 radius=14, fs=14, **kw):
        super().__init__(**kw)
        self.font_name = "Vazir"
        self.font_size = sp(fs)
        self.color = fg
        self.text = fa(text)
        self.bg = bg
        self.active_bg = active_bg
        self.active = False
        with self.canvas.before:
            self._color = Color(*bg)
            self._rect = RoundedRectangle(radius=[dp(radius)])
            self._border_color = Color(1, 1, 1, 0.06)
            self._border = Line(width=dp(1))
        self.bind(pos=self._redraw, size=self._redraw)
        self._radius = dp(radius)

    def _redraw(self, *args):
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, self._radius)

    def set_text(self, text):
        self.text = fa(text)

    def set_active(self, active):
        self.active = active
        self._color.rgba = self.active_bg if active else self.bg
        self._border_color.a = 0.0 if active else 0.06

    def on_press(self):
        self._color.a = 0.6

    def on_release(self):
        self._color.a = 1


class ShutterButton(ButtonBehavior, Widget):
    """دکمه‌ی گرد گرفتن عکس با حلقه‌ی پیشرفت تایمر."""
    inner = NumericProperty(1.0)       # برای انیمیشن فشردن
    progress = NumericProperty(0.0)    # ۰ تا ۱ برای شمارش معکوس

    def __init__(self, **kw):
        super().__init__(**kw)
        with self.canvas:
            Color(1, 1, 1, 0.95)
            self._ring = Line(width=dp(3))
            self._prog_color = Color(*YELLOW)
            self._prog = Line(width=dp(4), cap="round")
            self._inner_color = Color(1, 1, 1, 1)
            self._disc = Ellipse()
        self.bind(pos=self._redraw, size=self._redraw, inner=self._redraw,
                  progress=self._redraw)

    def _redraw(self, *args):
        cx, cy = self.center
        r = min(self.width, self.height) / 2 - dp(4)
        self._ring.circle = (cx, cy, r)
        if self.progress > 0:
            self._prog.circle = (cx, cy, r, 0, 360 * self.progress)
            self._prog_color.a = 1
        else:
            self._prog_color.a = 0
        ri = r * 0.8 * self.inner
        self._disc.pos = (cx - ri, cy - ri)
        self._disc.size = (ri * 2, ri * 2)

    def set_counting(self, counting):
        self._inner_color.rgba = RED if counting else (1, 1, 1, 1)

    def on_press(self):
        Animation(inner=0.82, d=0.08).start(self)

    def on_release(self):
        Animation(inner=1.0, d=0.15, t="out_back").start(self)


class SwitchCameraButton(ButtonBehavior, Widget):
    """دکمه‌ی گرد جابه‌جایی دوربین با آیکون دو فلش چرخان."""

    def __init__(self, **kw):
        super().__init__(**kw)
        with self.canvas:
            Color(*PANEL_LIGHT)
            self._bg = Ellipse()
            Color(*TEXT)
            self._arc1 = Line(width=dp(2), cap="round")
            self._arc2 = Line(width=dp(2), cap="round")
            self._head1 = Mesh(mode="triangles")
            self._head2 = Mesh(mode="triangles")
        self.bind(pos=self._redraw, size=self._redraw)

    def _arrow(self, mesh, cx, cy, r, angle_deg):
        a = math.radians(angle_deg)
        x, y = cx + r * math.sin(a), cy + r * math.cos(a)
        t = a + math.pi / 2          # جهت مماس روی دایره
        s = dp(5)
        p1 = (x + s * math.sin(t), y + s * math.cos(t))
        p2 = (x + s * 0.8 * math.sin(a), y + s * 0.8 * math.cos(a))
        p3 = (x - s * 0.8 * math.sin(a), y - s * 0.8 * math.cos(a))
        mesh.vertices = [p1[0], p1[1], 0, 0, p2[0], p2[1], 0, 0, p3[0], p3[1], 0, 0]
        mesh.indices = [0, 1, 2]

    def _redraw(self, *args):
        cx, cy = self.center
        R = min(self.width, self.height) / 2
        self._bg.pos = (cx - R, cy - R)
        self._bg.size = (2 * R, 2 * R)
        r = R * 0.45
        self._arc1.circle = (cx, cy, r, 20, 150)
        self._arc2.circle = (cx, cy, r, 200, 330)
        self._arrow(self._head1, cx, cy, r, 150)
        self._arrow(self._head2, cx, cy, r, 330)

    def on_press(self):
        Animation(opacity=0.6, d=0.05).start(self)

    def on_release(self):
        Animation(opacity=1, d=0.15).start(self)


class Thumb(ButtonBehavior, Widget):
    """عکس کوچک گرد (برای آخرین عکس و گالری)."""

    def __init__(self, path=None, radius=12, **kw):
        super().__init__(**kw)
        self.path = None
        self._radius = dp(radius)
        with self.canvas:
            self._bg_color = Color(*PANEL_LIGHT)
            self._bg = RoundedRectangle(radius=[self._radius])
            self._img_color = Color(1, 1, 1, 0)
            self._img = RoundedRectangle(radius=[self._radius])
            Color(1, 1, 1, 0.25)
            self._border = Line(width=dp(1.2))
        self.bind(pos=self._redraw, size=self._redraw)
        if path:
            self.set_image(path)

    def set_image(self, path):
        self.path = path
        if path and os.path.exists(path):
            tex = CoreImage(path, nocache=True).texture
            self._img.texture = square_region(tex)
            self._img_color.a = 1
        else:
            self._img.texture = None
            self._img_color.a = 0

    def _redraw(self, *args):
        for shape in (self._bg, self._img):
            shape.pos = self.pos
            shape.size = self.size
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, self._radius)


class GridOverlay(Widget):
    """خطوط راهنمای یک‌سوم (قانون یک‌سوم در عکاسی)."""

    def __init__(self, **kw):
        super().__init__(**kw)
        with self.canvas:
            Color(1, 1, 1, 0.35)
            self._lines = [Line(width=dp(1)) for _ in range(4)]
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *args):
        x, y, w, h = self.x, self.y, self.width, self.height
        self._lines[0].points = [x + w / 3, y, x + w / 3, y + h]
        self._lines[1].points = [x + 2 * w / 3, y, x + 2 * w / 3, y + h]
        self._lines[2].points = [x, y + h / 3, x + w, y + h / 3]
        self._lines[3].points = [x, y + 2 * h / 3, x + w, y + 2 * h / 3]


class Panel(BoxLayout):
    """کادر تیره‌ی گوشه‌گرد."""

    def __init__(self, color=PANEL, radius=16, **kw):
        super().__init__(**kw)
        with self.canvas.before:
            Color(*color)
            self._rect = RoundedRectangle(radius=[dp(radius)])
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *args):
        self._rect.pos = self.pos
        self._rect.size = self.size


# =========================================================
# دوربین نمایشی (وقتی دوربین واقعی پیدا نشود)
# =========================================================
def gradient_texture(top, bottom):
    """یک بافت عمودی شیب‌دار از رنگ بالا به رنگ پایین."""
    tex = Texture.create(size=(1, 64), colorfmt="rgb")
    buf = bytearray()
    for i in range(64):
        t = i / 63.0               # ردیف ۰ پایین تصویر است
        for c in range(3):
            buf.append(int(255 * (bottom[c] * (1 - t) + top[c] * t)))
    tex.blit_buffer(bytes(buf), colorfmt="rgb", bufferfmt="ubyte")
    return tex


class DemoCamera(Widget):
    """
    یک منظره‌ی متحرک که جای تصویر دوربین را می‌گیرد.
    index=0 منظره‌ی روز و index=1 منظره‌ی شب است (مثل دوربین عقب و جلو).
    """

    def __init__(self, index=0, **kw):
        super().__init__(**kw)
        self.index = index
        self.play = True
        self.t = 0.0
        random.seed(7)
        self.stars = [(random.random(), random.uniform(0.45, 1.0), random.uniform(1, 2.5))
                      for _ in range(70)]
        self.clouds = [(random.random(), random.uniform(0.65, 0.9), random.uniform(0.6, 1.2))
                       for _ in range(4)]
        self.bind(pos=self._draw, size=self._draw)
        Clock.schedule_interval(self._tick, 1 / 30.0)

    def _tick(self, dt):
        if self.play:
            self.t += dt
            self._draw()

    def _mountain(self, base, height, seed, color):
        rnd = random.Random(seed)
        x, y, w, h = self.x, self.y, self.width, self.height
        Color(*color)
        verts, idx = [], []
        steps = 24
        phase = rnd.uniform(0, 6)
        for i in range(steps + 1):
            px = x + w * i / steps
            ridge = (math.sin(i * 0.55 + phase) * 0.5 + math.sin(i * 1.3 + phase * 2) * 0.25
                     + 0.75) * height
            verts += [px, y + h * base + h * ridge, 0, 0, px, y, 0, 0]
            idx += [2 * i, 2 * i + 1]
        Mesh(vertices=verts, indices=idx, mode="triangle_strip")

    def _draw(self, *args):
        x, y, w, h = self.x, self.y, self.width, self.height
        night = self.index == 1
        self.canvas.clear()
        with self.canvas:
            if night:
                sky = gradient_texture((0.03, 0.04, 0.15), (0.16, 0.12, 0.35))
            else:
                sky = gradient_texture((0.22, 0.47, 0.85), (0.98, 0.72, 0.45))
            Color(1, 1, 1, 1)
            Rectangle(pos=self.pos, size=self.size, texture=sky)

            if night:
                for sx, sy, sr in self.stars:
                    twinkle = 0.5 + 0.5 * math.sin(self.t * 3 + sx * 50)
                    Color(1, 1, 1, 0.35 + 0.6 * twinkle)
                    Ellipse(pos=(x + sx * w, y + sy * h), size=(sr * dp(1), sr * dp(1)))
                # ماه
                mx, my, mr = x + w * 0.72, y + h * 0.78, dp(28)
                for k in range(5, 0, -1):
                    Color(0.85, 0.88, 1, 0.05)
                    Ellipse(pos=(mx - mr - k * dp(7), my - mr - k * dp(7)),
                            size=(2 * (mr + k * dp(7)),) * 2)
                Color(0.95, 0.95, 1, 1)
                Ellipse(pos=(mx - mr, my - mr), size=(2 * mr, 2 * mr))
                Color(0.03, 0.04, 0.15, 1)
                Ellipse(pos=(mx - mr + dp(12), my - mr + dp(8)), size=(2 * mr, 2 * mr))
            else:
                # خورشید با هاله
                sx, sy, sr = x + w * 0.3, y + h * (0.55 + 0.02 * math.sin(self.t * 0.5)), dp(30)
                for k in range(6, 0, -1):
                    Color(1, 0.9, 0.5, 0.07)
                    Ellipse(pos=(sx - sr - k * dp(9), sy - sr - k * dp(9)),
                            size=(2 * (sr + k * dp(9)),) * 2)
                Color(1, 0.95, 0.7, 1)
                Ellipse(pos=(sx - sr, sy - sr), size=(2 * sr, 2 * sr))
                # ابرها
                for cx, cy, cs in self.clouds:
                    px = x + ((cx + self.t * 0.015 * cs) % 1.3 - 0.15) * w
                    py = y + cy * h
                    Color(1, 1, 1, 0.85)
                    for ox, oy, rr in ((0, 0, 22), (20, 8, 26), (44, 0, 20), (22, -6, 22)):
                        rr = dp(rr) * cs
                        Ellipse(pos=(px + dp(ox) * cs - rr, py + dp(oy) * cs - rr),
                                size=(2 * rr, 2 * rr))

            if night:
                self._mountain(0.28, 0.16, 3, (0.10, 0.10, 0.25, 1))
                self._mountain(0.12, 0.14, 11, (0.06, 0.06, 0.16, 1))
                Color(0.03, 0.03, 0.09, 1)
                Rectangle(pos=self.pos, size=(w, h * 0.14))
            else:
                self._mountain(0.30, 0.16, 3, (0.45, 0.42, 0.62, 1))
                self._mountain(0.14, 0.14, 11, (0.25, 0.30, 0.45, 1))
                Color(0.12, 0.35, 0.30, 1)
                Rectangle(pos=self.pos, size=(w, h * 0.16))


# =========================================================
# GPS (اسلایدهای ۱۲ تا ۱۶ ارائه)
# =========================================================
class AndroidLocation:
    """
    GPS روی اندروید، مستقیماً با Pyjnius.

    Plyer 2.1.0 فقط onLocationChanged(Location) را دارد، ولی اندروید ۱۲ به بعد
    موقعیت‌ها را با onLocationChanged(List) می‌فرستد و Plyer هیچ موقعیتی نمی‌گیرد
    (همان مشکل اسلاید ۱۶ ارائه). طبق قاعده‌ی ارائه، وقتی Plyer کافی نیست سراغ
    Pyjnius می‌رویم و LocationManager خود اندروید را مستقیم صدا می‌زنیم.
    """

    PROVIDERS = ("gps", "network", "fused")   # ماهواره، شبکه، ترکیبی (اندروید ۱۲+)

    def __init__(self, on_location, on_status):
        from jnius import PythonJavaClass, autoclass, java_method

        self.on_location = on_location
        self.on_status = on_status
        Context = autoclass("android.content.Context")
        self.Looper = autoclass("android.os.Looper")
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        self.manager = activity.getSystemService(Context.LOCATION_SERVICE)
        owner = self

        class Listener(PythonJavaClass):
            __javainterfaces__ = ["android/location/LocationListener"]

            @java_method("(Landroid/location/Location;)V")
            def onLocationChanged(self, location):
                owner.deliver(location)

            # اندروید ۱۲ به بعد: چند موقعیت با هم؛ آخرینش را برمی‌داریم
            @java_method("(Ljava/util/List;)V", name="onLocationChanged")
            def onLocationChangedList(self, locations):
                if locations.size() > 0:
                    owner.deliver(locations.get(locations.size() - 1))

            @java_method("(I)V")
            def onFlushComplete(self, request_code):
                pass

            @java_method("(Ljava/lang/String;)V")
            def onProviderEnabled(self, provider):
                owner.on_status("provider-enabled", provider)

            @java_method("(Ljava/lang/String;)V")
            def onProviderDisabled(self, provider):
                owner.on_status("provider-disabled", provider)

            @java_method("(Ljava/lang/String;ILandroid/os/Bundle;)V")
            def onStatusChanged(self, provider, status, extras):
                pass

        # باید به listener ارجاع نگه داریم، وگرنه پایتون پاکش می‌کند و برنامه کرش می‌کند
        self.listener = Listener()

    def start(self, min_time, min_distance):
        """درخواست موقعیت از همه‌ی منبع‌های موجود؛ برمی‌گرداند: (منبع‌ها، روشن بودن Location)."""
        available = self.manager.getAllProviders()
        started = []
        for provider in self.PROVIDERS:
            try:
                if not available.contains(provider):
                    continue
                self.manager.requestLocationUpdates(provider, int(min_time), float(min_distance),
                                                    self.listener, self.Looper.getMainLooper())
                started.append(provider)
            except Exception:
                pass    # مثلاً اگر کاربر فقط «موقعیت تقریبی» داده باشد، gps مجاز نیست

        # آخرین موقعیت ذخیره‌شده‌ی گوشی را فوراً نشان می‌دهیم تا کاربر منتظر نماند
        best = None
        for provider in started:
            try:
                loc = self.manager.getLastKnownLocation(provider)
                if loc is not None and (best is None or loc.getTime() > best.getTime()):
                    best = loc
            except Exception:
                pass
        if best is not None:
            self.deliver(best, cached=True)

        enabled = False
        for provider in ("gps", "network"):
            try:
                enabled = enabled or bool(self.manager.isProviderEnabled(provider))
            except Exception:
                pass
        return started, enabled

    def stop(self):
        try:
            self.manager.removeUpdates(self.listener)
        except Exception:
            pass

    def deliver(self, location, cached=False):
        # مقدارها را همین‌جا (در ترد جاوا) می‌خوانیم و فقط عدد به پایتون می‌دهیم
        self.on_location(
            lat=location.getLatitude(), lon=location.getLongitude(),
            accuracy=location.getAccuracy() if location.hasAccuracy() else None,
            altitude=location.getAltitude() if location.hasAltitude() else None,
            speed=location.getSpeed() if location.hasSpeed() else None,
            bearing=location.getBearing() if location.hasBearing() else None,
            source=location.getProvider(), cached=cached)


class GpsService:
    """
    مدیریت GPS: روی اندروید با کلاس AndroidLocation (Pyjnius) و در بقیه‌ی سیستم‌ها با Plyer.
    اگر Plyer یا GPS در دستگاه نباشد (مثلاً روی ویندوز)، NotImplementedError
    می‌گیریم و موقعیت را شبیه‌سازی می‌کنیم تا برنامه قابل تست باشد.
    """

    def __init__(self, on_update):
        self.on_update = on_update
        self.mode = "off"          # off / waiting / real / demo / denied
        self.data = None
        self.updates = 0
        self.track = []
        self.status_text = "خاموش"
        self._demo_event = None
        self._demo_angle = 0.0
        self._android = None

    def start(self):
        if self.mode in ("real", "waiting", "demo"):
            return
        if platform == "android":
            try:
                self._android = AndroidLocation(self._on_location, self._on_status)
                providers, enabled = self._android.start(1000, 1)
                if not providers:
                    raise RuntimeError("no location provider")
                self.mode = "waiting"
                self.status_text = ("در انتظار موقعیت..." if enabled
                                    else "سرویس موقعیت (Location) گوشی خاموش است")
                self.on_update()
                return
            except Exception:
                self._android = None      # اگر نشد، با Plyer امتحان می‌کنیم
        try:
            if gps is None:
                raise NotImplementedError
            gps.configure(on_location=self._on_location, on_status=self._on_status)
            gps.start(minTime=1000, minDistance=1)
            self.mode = "waiting"
            self.status_text = "در انتظار ماهواره..."
        except NotImplementedError:
            self._start_demo("شبیه‌سازی (این دستگاه GPS ندارد)")
        except Exception:
            # مثلاً در Pydroid که کلاس‌های جاوای Kivy در دسترس نیستند
            self._start_demo("GPS در دسترس نیست — شبیه‌سازی")
        self.on_update()

    def _start_demo(self, text):
        self.mode = "demo"
        self.status_text = text
        self._demo_event = Clock.schedule_interval(self._demo_tick, 1.0)
        self._demo_tick(0)

    def stop(self):
        if self.mode in ("real", "waiting"):
            if self._android is not None:
                self._android.stop()
                self._android = None
            else:
                try:
                    gps.stop()
                except Exception:
                    pass
            self.mode = "off"
        elif self.mode == "demo":
            if self._demo_event:
                self._demo_event.cancel()
            self.mode = "off"

    def set_denied(self):
        self.mode = "denied"
        self.status_text = "مجوز موقعیت داده نشد"
        self.on_update()

    SOURCES = {"gps": "GPS فعال است (ماهواره)",
               "network": "موقعیت از شبکه (دقت کمتر)",
               "fused": "موقعیت ترکیبی (ماهواره و شبکه)"}

    @mainthread
    def _on_location(self, **kw):
        # فقط lat و lon تضمین شده‌اند؛ بقیه را با get می‌خوانیم (اسلاید ۱۵)
        if kw.get("cached"):
            self.status_text = "آخرین موقعیت ذخیره‌شده — در انتظار موقعیت جدید..."
        else:
            self.mode = "real"
            self.status_text = self.SOURCES.get(kw.get("source"), "GPS فعال است")
        self._store(kw["lat"], kw["lon"], kw.get("accuracy"), kw.get("altitude"),
                    kw.get("speed"), kw.get("bearing"))

    @mainthread
    def _on_status(self, stype, status):
        # status نام منبع است (gps یا network)؛ فقط خاموش/روشن شدن ماهواره را گزارش می‌کنیم
        if status not in ("gps", None) and self._android is not None:
            return
        if stype == "provider-disabled":
            self.status_text = "سرویس موقعیت (Location) گوشی خاموش است"
        elif stype == "provider-enabled" and self.mode != "real":
            self.status_text = "در انتظار موقعیت..."
        self.on_update()

    def _demo_tick(self, dt):
        # حرکت آرام روی یک دایره‌ی کوچک دور مرکز نمایشی
        self._demo_angle += 0.12
        r = 0.0012
        lat = DEMO_CENTER[0] + r * math.sin(self._demo_angle) + random.uniform(-4e-5, 4e-5)
        lon = DEMO_CENTER[1] + r * 1.4 * math.cos(self._demo_angle) + random.uniform(-4e-5, 4e-5)
        self._store(lat, lon, random.uniform(4, 12), 1190 + random.uniform(-3, 3),
                    random.uniform(0.8, 1.6), (math.degrees(self._demo_angle) + 90) % 360)

    def _store(self, lat, lon, acc, alt, speed, bearing):
        self.data = {"lat": lat, "lon": lon, "accuracy": acc, "altitude": alt,
                     "speed": speed, "bearing": bearing, "time": datetime.now()}
        self.updates += 1
        self.track.append((lat, lon))
        self.track = self.track[-40:]
        self.on_update()


class TrackView(Widget):
    """نمایش مسیر چند موقعیت آخر به شکل یک خط درخشان."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.points = []
        self.bind(pos=self._draw, size=self._draw)

    def set_points(self, points):
        self.points = list(points)
        self._draw()

    def _draw(self, *args):
        self.canvas.clear()
        with self.canvas:
            Color(1, 1, 1, 0.05)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            Color(1, 1, 1, 0.07)
            for i in range(1, 4):
                Line(points=[self.x, self.y + self.height * i / 4,
                             self.right, self.y + self.height * i / 4], width=1)
            if len(self.points) < 2:
                return
            lats = [p[0] for p in self.points]
            lons = [p[1] for p in self.points]
            span = max(max(lats) - min(lats), max(lons) - min(lons), 1e-5)
            pad = dp(12)
            mid_lat, mid_lon = (max(lats) + min(lats)) / 2, (max(lons) + min(lons)) / 2
            scale = (min(self.width, self.height) - 2 * pad) / span
            pts = []
            for la, lo in self.points:
                pts += [self.center_x + (lo - mid_lon) * scale,
                        self.center_y + (la - mid_lat) * scale]
            Color(*TEAL[:3], 0.25)
            Line(points=pts, width=dp(4), joint="round", cap="round")
            Color(*TEAL)
            Line(points=pts, width=dp(1.6), joint="round", cap="round")
            Color(*YELLOW)
            Ellipse(pos=(pts[-2] - dp(5), pts[-1] - dp(5)), size=(dp(10), dp(10)))


# =========================================================
# صفحه‌ی دوربین
# =========================================================
class CameraScreen(Screen):

    def __init__(self, app, **kw):
        super().__init__(**kw)
        self.app = app
        self.cam = None
        self.real_camera = False
        self.cam_index = 0
        self.rotation = 0
        self.filter_index = 0
        self.timer_index = 0
        self.countdown = 0
        self._countdown_event = None
        self.filter_buttons = []

        root = FloatLayout()
        self.add_widget(root)

        # ---------- ناحیه‌ی تصویر (هر چه داخل این است در عکس ذخیره می‌شود) ----------
        self.viewport = RelativeLayout(size_hint=(1, 0.64), pos_hint={"x": 0, "top": 0.87})
        self.effect = EffectWidget()
        self.viewport.add_widget(self.effect)
        self.effect.bind(size=self._layout_camera)

        # مهر مکان و زمان پایین عکس
        self.stamp = Label(font_name="Vazir", font_size=sp(12), color=(1, 1, 1, 0.95),
                           size_hint=(1, None), height=dp(30), pos_hint={"x": 0, "y": 0},
                           halign="center", valign="middle")
        with self.stamp.canvas.before:
            Color(0, 0, 0, 0.45)
            self._stamp_bg = Rectangle()
        self.stamp.bind(pos=self._stamp_bg_update, size=self._stamp_bg_update)
        self.viewport.add_widget(self.stamp)
        root.add_widget(self.viewport)

        # روی تصویر ولی خارج از عکس: خطوط راهنما، شمارش معکوس، فلش
        self.grid = GridOverlay(size_hint=(1, 0.64), pos_hint={"x": 0, "top": 0.87}, opacity=0)
        root.add_widget(self.grid)

        self.count_label = Label(font_name="Vazir", bold=True, font_size=sp(110),
                                 color=(1, 1, 1, 0.9), size_hint=(1, 0.64),
                                 pos_hint={"x": 0, "top": 0.87}, opacity=0)
        root.add_widget(self.count_label)

        self.flash = Widget(size_hint=(1, 0.64), pos_hint={"x": 0, "top": 0.87}, opacity=0)
        with self.flash.canvas:
            Color(1, 1, 1, 1)
            self._flash_rect = Rectangle()
        self.flash.bind(pos=lambda w, p: setattr(self._flash_rect, "pos", p),
                        size=lambda w, s: setattr(self._flash_rect, "size", s))
        root.add_widget(self.flash)

        # ---------- نوار بالا: وضعیت GPS + راهنما ----------
        top = BoxLayout(size_hint=(1, None), height=dp(52), pos_hint={"top": 1},
                        padding=(dp(10), dp(8), dp(10), 0), spacing=dp(8))
        self.help_btn = RoundButton("؟", fs=18, size_hint_x=None, width=dp(44), radius=22)
        self.help_btn.bind(on_release=lambda *a: self.app.go("help"))
        self.gps_chip = RoundButton("", fs=13)
        self.gps_chip.bind(on_release=lambda *a: self.toggle_gps_panel())
        with self.gps_chip.canvas.after:
            self._dot_color = Color(*YELLOW)
            self._dot = Ellipse(size=(dp(10), dp(10)))
        self.gps_chip.bind(pos=self._dot_update, size=self._dot_update)
        top.add_widget(self.help_btn)
        top.add_widget(self.gps_chip)
        root.add_widget(top)

        # ---------- نوار ابزار: تایمر، خطوط، مهر، چرخش ----------
        tools = BoxLayout(size_hint=(1, None), height=dp(38), pos_hint={"top": 0.93},
                          padding=(dp(10), 0), spacing=dp(6))
        self.rotate_btn = RoundButton("چرخش", fs=12)
        self.rotate_btn.bind(on_release=lambda *a: self.rotate_preview())
        self.stamp_btn = RoundButton("مهر مکان", fs=12, active_bg=TEAL)
        self.stamp_btn.bind(on_release=lambda *a: self.toggle_stamp())
        self.grid_btn = RoundButton("خطوط", fs=12, active_bg=TEAL)
        self.grid_btn.bind(on_release=lambda *a: self.toggle_grid())
        self.timer_btn = RoundButton("تایمر: خاموش", fs=12, active_bg=YELLOW)
        self.timer_btn.bind(on_release=lambda *a: self.cycle_timer())
        for b in (self.rotate_btn, self.stamp_btn, self.grid_btn, self.timer_btn):
            tools.add_widget(b)
        self.stamp_btn.set_active(True)
        root.add_widget(tools)

        # ---------- نوار فیلترها ----------
        self.filter_scroll = ScrollView(size_hint=(1, None), height=dp(42),
                                        pos_hint={"y": 0.155}, do_scroll_y=False,
                                        bar_width=0)
        strip = BoxLayout(size_hint=(None, 1), spacing=dp(6), padding=(dp(10), dp(4)))
        strip.bind(minimum_width=strip.setter("width"))
        # فارسی از راست به چپ است، پس فیلتر اول را سمت راست می‌گذاریم
        for i in reversed(range(len(FILTERS))):
            b = RoundButton(FILTERS[i][0], fs=13, size_hint_x=None, width=dp(84), radius=17)
            b.bind(on_release=lambda btn, k=i: self.set_filter(k))
            self.filter_buttons.insert(0, b)
            strip.add_widget(b)
        self.filter_scroll.add_widget(strip)
        self.filter_scroll.scroll_x = 1
        root.add_widget(self.filter_scroll)

        # ---------- نوار پایین: گالری، دکمه‌ی عکس، جابه‌جایی دوربین ----------
        bottom = BoxLayout(size_hint=(1, 0.14), pos_hint={"y": 0.01},
                           padding=(dp(28), dp(6)), spacing=dp(10))
        self.thumb = Thumb(size_hint=(None, None), size=(dp(54), dp(54)))
        self.thumb.bind(on_release=lambda *a: self.app.go("gallery"))
        self.shutter = ShutterButton(size_hint=(None, None), size=(dp(82), dp(82)))
        self.shutter.bind(on_release=lambda *a: self.on_shutter())
        self.switch_btn = SwitchCameraButton(size_hint=(None, None), size=(dp(54), dp(54)))
        self.switch_btn.bind(on_release=lambda *a: self.switch_camera())
        for w in (self.thumb, self.shutter, self.switch_btn):
            cell = AnchorLayout(anchor_x="center", anchor_y="center")
            cell.add_widget(w)
            bottom.add_widget(cell)
        root.add_widget(bottom)

        # ---------- برچسب حالت نمایشی ----------
        self.demo_badge = make_label("", fs=11, color=YELLOW, size_hint=(1, None),
                                     height=dp(18), pos_hint={"y": 0.215})
        root.add_widget(self.demo_badge)

        # ---------- پیام کوتاه ----------
        self.toast = make_label("", fs=13, size_hint=(None, None),
                                pos_hint={"center_x": 0.5, "y": 0.3}, opacity=0)
        self.toast.size = (dp(260), dp(40))
        with self.toast.canvas.before:
            Color(0, 0, 0, 0.75)
            self._toast_bg = RoundedRectangle(radius=[dp(20)])
        self.toast.bind(pos=self._toast_bg_update, size=self._toast_bg_update)
        root.add_widget(self.toast)

        # ---------- پنل جزئیات GPS ----------
        self.gps_panel = self._build_gps_panel()
        root.add_widget(self.gps_panel)

        self.set_filter(0)
        Clock.schedule_interval(self._pulse, 1 / 20.0)
        Clock.schedule_interval(lambda dt: self.update_stamp(), 1.0)
        self._pulse_t = 0

    # ---------------- ساخت پنل GPS ----------------
    def _build_gps_panel(self):
        panel = Panel(orientation="vertical", size_hint=(0.94, None), height=dp(330),
                      pos_hint={"center_x": 0.5, "top": 0.86}, padding=dp(14), spacing=dp(6),
                      opacity=0, disabled=True, color=(0.07, 0.09, 0.13, 0.97))
        panel.add_widget(make_label("موقعیت مکانی (GPS)", fs=16, bold=True, color=TEAL,
                                    size_hint_y=None, height=dp(28), halign="right"))
        self.gps_status = make_label("", fs=12, color=MUTED, size_hint_y=None,
                                     height=dp(20), halign="right")
        panel.add_widget(self.gps_status)

        grid = GridLayout(cols=2, size_hint_y=None, height=dp(150), spacing=dp(6))
        self.gps_fields = {}
        # GridLayout از چپ پر می‌شود؛ برای راست‌به‌چپ، در هر ردیف خانه‌ی دوم را اول می‌گذاریم
        for key, title in (("lon", "طول جغرافیایی"), ("lat", "عرض جغرافیایی"),
                           ("altitude", "ارتفاع"), ("accuracy", "دقت"),
                           ("updates", "تعداد گزارش‌ها"), ("speed", "سرعت")):
            cell = Panel(orientation="vertical", color=(1, 1, 1, 0.05), radius=10,
                         padding=(dp(10), dp(4)))
            cell.add_widget(make_label(title, fs=11, color=MUTED, halign="right"))
            val = make_label("—", fs=14, bold=True, halign="right")
            cell.add_widget(val)
            self.gps_fields[key] = val
            grid.add_widget(cell)
        panel.add_widget(grid)
        panel.add_widget(make_label("مسیر حرکت (۴۰ موقعیت آخر)", fs=11, color=MUTED,
                                    size_hint_y=None, height=dp(18), halign="right"))
        self.track_view = TrackView()
        panel.add_widget(self.track_view)
        return panel

    # ---------------- دوربین ----------------
    def start_camera(self):
        """ساخت ویجت دوربین؛ اگر دوربین نبود از دوربین نمایشی استفاده می‌کنیم."""
        cam, real = self._make_camera(self.cam_index)
        self._install_camera(cam, real)

    def _install_camera(self, cam, real):
        if self.cam is not None:
            self.effect.remove_widget(self.cam)
        self.cam, self.real_camera = cam, real
        self.cam.size_hint = (None, None)
        with self.cam.canvas.before:
            PushMatrix()
            self._rot = Rotate(angle=self.rotation)
        with self.cam.canvas.after:
            PopMatrix()
        self.effect.add_widget(self.cam)
        self._layout_camera()
        if self.real_camera:
            self.demo_badge.text = ""
        else:
            self.demo_badge.text = fa("دوربین پیدا نشد — حالت نمایشی")

    def _make_camera(self, index):
        try:
            from kivy.core.camera import Camera as CoreCamera
            if CoreCamera is None:
                raise RuntimeError("no camera provider")
            cam = Camera(index=index, resolution=(640, 480), play=True, fit_mode="cover")
            return cam, True
        except Exception:
            return DemoCamera(index=index), False

    def _layout_camera(self, *args):
        """جای دوربین را وسط تنظیم می‌کند؛ در چرخش ۹۰ درجه طول و عرض جابه‌جا می‌شوند."""
        if self.cam is None:
            return
        w, h = self.effect.size
        if self.rotation % 180:
            self.cam.size = (h, w)
        else:
            self.cam.size = (w, h)
        self.cam.pos = ((w - self.cam.width) / 2, (h - self.cam.height) / 2)
        self._rot.origin = (w / 2, h / 2)
        self._rot.angle = self.rotation

    def stop_camera(self):
        """
        هنگام رفتن برنامه به پس‌زمینه (on_pause).
        دوربین واقعی را کامل آزاد می‌کنیم: اندروید دوربین را از برنامه‌های پس‌زمینه
        پس می‌گیرد و روشن کردن دوباره‌ی همان دوربین قدیمی خطای startPreview failed می‌دهد.
        """
        if self.cam is None:
            return
        if not self.real_camera:
            self.cam.play = False
            return
        try:
            self.cam.play = False
            core = getattr(self.cam, "_camera", None)
            if core is not None and hasattr(core, "_release_camera"):
                core._release_camera()          # آزاد کردن android.hardware.Camera
        except Exception:
            pass
        self.effect.remove_widget(self.cam)
        self.cam = None
        self._camera_released = True

    def resume_camera(self):
        """هنگام برگشتن به برنامه (on_resume): دوربین را از نو می‌سازیم."""
        if getattr(self, "_camera_released", False):
            Clock.schedule_once(lambda dt: self._reopen_camera(0), 0.3)
        elif self.cam is not None:
            self.cam.play = True

    def _reopen_camera(self, attempt):
        try:
            cam = Camera(index=self.cam_index, resolution=(640, 480), play=True, fit_mode="cover")
        except Exception:
            # ممکن است اندروید هنوز دوربین را به برنامه برنگردانده باشد؛ چند بار دیگر امتحان می‌کنیم
            if attempt < 6:
                Clock.schedule_once(lambda dt: self._reopen_camera(attempt + 1), 0.5)
            else:
                self.show_toast("دوربین در دسترس نیست؛ برنامه را دوباره باز کنید")
            return
        self._camera_released = False
        self._install_camera(cam, True)

    def switch_camera(self):
        if self.cam is None:
            return
        new_index = 1 - self.cam_index
        if self.real_camera:
            old = self.cam_index
            try:
                self.cam.play = False
                self.cam.index = new_index
                self.cam.play = True
                self.cam_index = new_index
            except Exception:
                self.cam_index = old
                self.cam.index = old
                self.cam.play = True
                self.show_toast("دوربین دیگری پیدا نشد")
                return
        else:
            self.cam_index = new_index
            self.cam.index = new_index
            self.cam._draw()
        self.show_toast("دوربین جلو" if self.cam_index == 1 else "دوربین عقب")

    def rotate_preview(self):
        self.rotation = (self.rotation - 90) % 360
        self._layout_camera()
        self.show_toast("چرخش: " + fa_num(self.rotation) + " درجه")

    # ---------------- ابزارها ----------------
    def set_filter(self, index):
        self.filter_index = index
        self.effect.effects = FILTERS[index][1]()
        for i, b in enumerate(self.filter_buttons):
            b.set_active(i == index)

    def cycle_timer(self):
        self.timer_index = (self.timer_index + 1) % len(TIMERS)
        sec = TIMERS[self.timer_index]
        self.timer_btn.set_text("تایمر: خاموش" if sec == 0 else "تایمر: " + fa_num(sec) + " ثانیه")
        self.timer_btn.set_active(sec > 0)
        self.timer_btn.color = BG if sec > 0 else TEXT

    def toggle_grid(self):
        on = self.grid.opacity == 0
        self.grid.opacity = 1 if on else 0
        self.grid_btn.set_active(on)

    def toggle_stamp(self):
        on = self.stamp.opacity == 0
        self.stamp.opacity = 1 if on else 0
        self.stamp_btn.set_active(on)

    def update_stamp(self):
        text = jalali_text(datetime.now())
        data = self.app.gps.data
        if data:
            text += "   |   %.5f , %.5f" % (data["lat"], data["lon"])
        else:
            text += "   |   " + fa("بدون موقعیت")
        self.stamp.text = text

    # ---------------- عکس گرفتن ----------------
    def on_shutter(self):
        if self.countdown > 0:            # فشار دوباره = لغو تایمر
            self._stop_countdown()
            self.show_toast("تایمر لغو شد")
            return
        sec = TIMERS[self.timer_index]
        if sec == 0:
            self.take_photo()
            return
        self.countdown = sec
        self.count_label.text = fa_num(sec)
        self.count_label.opacity = 1
        self.shutter.set_counting(True)
        self._countdown_total = sec
        self._countdown_event = Clock.schedule_interval(self._countdown_tick, 1.0)

    def _countdown_tick(self, dt):
        self.countdown -= 1
        self.shutter.progress = 1 - self.countdown / self._countdown_total
        if self.countdown <= 0:
            self._stop_countdown()
            self.take_photo()
        else:
            self.count_label.text = fa_num(self.countdown)
            self.count_label.font_size = sp(140)
            Animation(font_size=sp(110), d=0.3).start(self.count_label)

    def _stop_countdown(self):
        if self._countdown_event:
            self._countdown_event.cancel()
        self.countdown = 0
        self.count_label.opacity = 0
        self.shutter.progress = 0
        self.shutter.set_counting(False)

    def take_photo(self):
        if self.cam is None:
            self.show_toast("دوربین در حال آماده شدن است")
            return
        self.update_stamp()
        path, name = self.app.new_photo_path()
        # مثل export_to_png، ولی کانال شفافیت (alpha) را کامل می‌کنیم؛ چون رنگ‌های
        # نیمه‌شفاف (هاله‌ها، نوار مهر) در FBO شفافیت عکس را کم می‌کنند
        image = self.viewport.export_as_image()
        pixels = bytearray(image.texture.pixels)
        pixels[3::4] = bytes([255]) * (len(pixels) // 4)
        image.texture.blit_buffer(bytes(pixels), colorfmt="rgba", bufferfmt="ubyte")
        image.save(path, flipped=False)
        data = self.app.gps.data
        self.app.add_photo(name, {
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "lat": data["lat"] if data else None,
            "lon": data["lon"] if data else None,
            "accuracy": data["accuracy"] if data else None,
            "gps_mode": self.app.gps.mode,
            "filter": FILTERS[self.filter_index][0],
            "camera": "جلو" if self.cam_index == 1 else "عقب",
        })
        # فلش سفید و لرزش کوتاه
        self.flash.opacity = 0.9
        Animation(opacity=0, d=0.35).start(self.flash)
        if platform == "android":
            try:
                from plyer import vibrator
                vibrator.vibrate(0.05)
            except Exception:
                pass
        self.thumb.set_image(path)
        self.thumb.size = (dp(62), dp(62))
        Animation(size=(dp(54), dp(54)), d=0.3, t="out_back").start(self.thumb)
        self.show_toast("عکس ذخیره شد")

    # ---------------- GPS ----------------
    def toggle_gps_panel(self):
        show = self.gps_panel.opacity == 0
        self.gps_panel.disabled = not show
        Animation(opacity=1 if show else 0, d=0.2).start(self.gps_panel)

    def refresh_gps(self):
        g = self.app.gps
        d = g.data
        if g.mode == "denied":
            self.gps_chip.set_text("موقعیت: مجوز داده نشد")
            self._dot_color.rgba = RED
        elif d is None:
            self.gps_chip.set_text("در حال گرفتن موقعیت...")
            self._dot_color.rgba = YELLOW
        else:
            # متن فارسی و مختصات انگلیسی را جدا می‌سازیم تا ترتیبشان به هم نریزد
            acc = d["accuracy"]
            acc_txt = ("    " + fa("دقت " + fa_num(int(acc)) + " متر")) if acc else ""
            self.gps_chip.text = "%.5f , %.5f" % (d["lat"], d["lon"]) + acc_txt
            self._dot_color.rgba = TEAL if g.mode == "real" else YELLOW

        self.gps_status.text = fa("وضعیت: " + g.status_text)
        f = self.gps_fields
        if d:
            f["lat"].text = "%.6f" % d["lat"]
            f["lon"].text = "%.6f" % d["lon"]
            f["accuracy"].text = fa(fa_num(round(d["accuracy"], 1)) + " متر") if d["accuracy"] else "—"
            f["altitude"].text = fa(fa_num(int(d["altitude"])) + " متر") if d["altitude"] else "—"
            f["speed"].text = fa(fa_num(round(d["speed"], 1)) + " متر بر ثانیه") if d["speed"] else "—"
        f["updates"].text = fa_num(g.updates)
        self.track_view.set_points(g.track)

    # ---------------- ظاهر ----------------
    def _pulse(self, dt):
        self._pulse_t += dt
        self._dot_color.a = 0.55 + 0.45 * math.sin(self._pulse_t * 4)

    def _dot_update(self, *args):
        c = self.gps_chip
        self._dot.pos = (c.right - dp(20), c.center_y - dp(5))

    def _stamp_bg_update(self, *args):
        self._stamp_bg.pos = self.stamp.pos
        self._stamp_bg.size = self.stamp.size

    def _toast_bg_update(self, *args):
        self._toast_bg.pos = self.toast.pos
        self._toast_bg.size = self.toast.size

    def show_toast(self, text):
        Animation.cancel_all(self.toast)
        self.toast.text = fa(text)
        self.toast.opacity = 1
        Clock.unschedule(self._hide_toast)
        Clock.schedule_once(self._hide_toast, 1.4)

    def _hide_toast(self, dt):
        Animation(opacity=0, d=0.3).start(self.toast)


# =========================================================
# صفحه‌ی گالری
# =========================================================
def header_bar(title, on_back, right_widget=None):
    bar = BoxLayout(size_hint=(1, None), height=dp(56), padding=(dp(10), dp(8)), spacing=dp(8))
    back = RoundButton("بازگشت", fs=13, size_hint_x=None, width=dp(84))
    back.bind(on_release=lambda *a: on_back())
    bar.add_widget(back)
    if right_widget is not None:
        bar.add_widget(right_widget)
    bar.add_widget(make_label(title, fs=18, bold=True, halign="right"))
    return bar


class GalleryScreen(Screen):

    def __init__(self, app, **kw):
        super().__init__(**kw)
        self.app = app
        root = BoxLayout(orientation="vertical")
        self.add_widget(root)
        self.count_label = make_label("", fs=12, color=MUTED, size_hint_x=None, width=dp(90))
        root.add_widget(header_bar("گالری عکس‌ها", lambda: app.go("camera"), self.count_label))

        self.scroll = ScrollView(bar_width=dp(3))
        self.grid = GridLayout(cols=3, spacing=dp(6), padding=dp(10), size_hint_y=None)
        self.grid.bind(minimum_height=self.grid.setter("height"))
        self.scroll.add_widget(self.grid)
        root.add_widget(self.scroll)

        self.empty = make_label("هنوز عکسی نگرفته‌اید\nاز صفحه‌ی دوربین یک عکس بگیرید",
                                fs=15, color=MUTED, size_hint=(1, None), height=dp(80),
                                pos_hint={"center_y": 0.5})

    def on_pre_enter(self, *args):
        self.grid.clear_widgets()
        photos = self.app.list_photos()
        self.count_label.text = fa(fa_num(len(photos)) + " عکس")
        if self.empty.parent:
            self.empty.parent.remove_widget(self.empty)
        if not photos:
            self.add_widget(self.empty)
            return
        size = (Window.width - dp(20) - dp(12)) / 3
        for name in photos:
            t = Thumb(path=os.path.join(self.app.photos_dir, name), radius=10,
                      size_hint=(None, None), size=(size, size))
            t.bind(on_release=lambda w, n=name: self.app.open_photo(n))
            self.grid.add_widget(t)


# =========================================================
# صفحه‌ی نمایش یک عکس
# =========================================================
class ViewerScreen(Screen):

    def __init__(self, app, **kw):
        super().__init__(**kw)
        self.app = app
        self.name_ = None
        root = BoxLayout(orientation="vertical")
        self.add_widget(root)
        root.add_widget(header_bar("نمایش عکس", lambda: app.go("gallery")))

        self.image = Image(fit_mode="contain", nocache=True)
        root.add_widget(self.image)

        info = Panel(orientation="vertical", size_hint=(1, None), height=dp(180),
                     padding=(dp(16), dp(12)), spacing=dp(4), radius=0)
        self.info_labels = []
        for _ in range(4):
            lbl = make_label("", fs=13, halign="right")
            self.info_labels.append(lbl)
            info.add_widget(lbl)
        btns = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10), padding=(0, dp(4)))
        self.delete_btn = RoundButton("حذف", bg=(0.35, 0.12, 0.15, 1), fs=14)
        self.delete_btn.bind(on_release=lambda *a: self.confirm_delete())
        self.map_btn = RoundButton("نمایش روی نقشه", bg=(0.10, 0.30, 0.45, 1), fs=14)
        self.map_btn.bind(on_release=lambda *a: self.open_map())
        btns.add_widget(self.delete_btn)
        btns.add_widget(self.map_btn)
        info.add_widget(btns)
        root.add_widget(info)

    def show(self, name):
        self.name_ = name
        self.image.source = os.path.join(self.app.photos_dir, name)
        self.image.reload()
        meta = self.app.meta.get(name, {})
        when = meta.get("time")
        if when:
            when = jalali_text(datetime.strptime(when, "%Y-%m-%d %H:%M:%S"))
        lines = ["تاریخ: " + (when or "نامشخص")]
        lines = [fa(line) for line in lines]
        if meta.get("lat") is not None:
            # مختصات را جدا می‌چسبانیم تا الگوریتم bidi ترتیب دو عدد را برعکس نکند
            loc = "%.5f , %.5f  " % (meta["lat"], meta["lon"])
            title = "مکان (شبیه‌سازی):" if meta.get("gps_mode") == "demo" else "مکان:"
            lines.append(loc + fa(title))
        else:
            lines.append(fa("مکان: ثبت نشده"))
        lines.append(fa("فیلتر: " + meta.get("filter", "عادی") + "    دوربین: "
                        + meta.get("camera", "عقب")))
        lines.append(name + "  " + fa("فایل:"))
        for lbl, text in zip(self.info_labels, lines):
            lbl.text = text
        self.map_btn.disabled = meta.get("lat") is None
        self.map_btn.opacity = 0.4 if self.map_btn.disabled else 1

    def open_map(self):
        meta = self.app.meta.get(self.name_, {})
        if meta.get("lat") is None:
            return
        lat, lon = meta["lat"], meta["lon"]
        open_url("https://www.openstreetmap.org/?mlat=%.6f&mlon=%.6f#map=17/%.6f/%.6f"
                 % (lat, lon, lat, lon))

    def confirm_delete(self):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(12))
        box.add_widget(make_label("این عکس برای همیشه حذف شود؟", fs=15))
        row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
        no = RoundButton("انصراف", fs=14)
        yes = RoundButton("حذف", bg=RED, fs=14)
        row.add_widget(no)
        row.add_widget(yes)
        box.add_widget(row)
        popup = Popup(title=fa("حذف عکس"), title_font="Vazir", title_align="right",
                      content=box, size_hint=(0.85, None), height=dp(190),
                      separator_color=RED, background_color=(0.1, 0.12, 0.17, 1))
        no.bind(on_release=lambda *a: popup.dismiss())
        yes.bind(on_release=lambda *a: (popup.dismiss(), self.app.delete_photo(self.name_)))
        popup.open()


# =========================================================
# صفحه‌ی راهنما
# =========================================================
class HelpScreen(Screen):

    ITEMS = [
        (BLUE, "گرفتن عکس", "دکمه‌ی سفید بزرگ پایین صفحه"),
        (BLUE, "جابه‌جایی دوربین", "دکمه‌ی دو فلش، سمت راست پایین"),
        (TEAL, "فیلترها", "عادی، سیاه‌وسفید، قدیمی، سرد، نگاتیو، پیکسلی"),
        (YELLOW, "تایمر", "خاموش، ۳ یا ۱۰ ثانیه؛ فشار دوباره لغو می‌کند"),
        (TEAL, "خطوط راهنما", "تقسیم تصویر به سه قسمت برای کادربندی"),
        (TEAL, "مهر مکان", "تاریخ شمسی و مختصات روی عکس چاپ می‌شود"),
        (BLUE, "چرخش", "اصلاح پیش‌نمایش چرخیده (مشکل رایج اندروید)"),
        (YELLOW, "GPS", "روی نوار بالا بزنید تا جزئیات و مسیر را ببینید"),
        (BLUE, "گالری", "عکس کوچک سمت چپ پایین؛ دیدن، نقشه و حذف"),
    ]

    def __init__(self, app, **kw):
        super().__init__(**kw)
        root = BoxLayout(orientation="vertical")
        self.add_widget(root)
        root.add_widget(header_bar("راهنمای لنزیاب", lambda: app.go("camera")))
        scroll = ScrollView(bar_width=dp(3))
        box = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(12), spacing=dp(8))
        box.bind(minimum_height=box.setter("height"))
        for color, title, desc in self.ITEMS:
            card = Panel(orientation="horizontal", size_hint_y=None, height=dp(62),
                         padding=(dp(14), dp(6)), color=(0.09, 0.12, 0.17, 1), radius=14)
            texts = BoxLayout(orientation="vertical")
            texts.add_widget(make_label(title, fs=14, bold=True, halign="right"))
            texts.add_widget(make_label(desc, fs=11, color=MUTED, halign="right"))
            card.add_widget(texts)
            bar = Widget(size_hint_x=None, width=dp(6))
            with bar.canvas:
                Color(*color)
                r = RoundedRectangle(radius=[dp(3)])
            bar.bind(pos=lambda w, p, r=r: setattr(r, "pos", p),
                     size=lambda w, s, r=r: setattr(r, "size", s))
            card.add_widget(Widget(size_hint_x=None, width=dp(10)))
            card.add_widget(bar)
            box.add_widget(card)
        box.add_widget(make_label("ساخته‌شده با Python و Kivy — دوربین با ویجت Camera،\n"
                                  "موقعیت با Plyer و فیلترها با EffectWidget",
                                  fs=11, color=MUTED, size_hint_y=None, height=dp(50)))
        scroll.add_widget(box)
        root.add_widget(scroll)


# =========================================================
# برنامه‌ی اصلی
# =========================================================
class LenzyabApp(App):
    title = "Lenzyab"

    def build(self):
        self.photos_dir = os.path.join(self.user_data_dir, "photos")
        os.makedirs(self.photos_dir, exist_ok=True)
        self.meta_path = os.path.join(self.photos_dir, "photos.json")
        self.meta = self.load_meta()

        self.gps = GpsService(on_update=self._gps_updated)

        self.sm = ScreenManager(transition=FadeTransition(duration=0.18))
        self.camera_screen = CameraScreen(self, name="camera")
        self.gallery_screen = GalleryScreen(self, name="gallery")
        self.viewer_screen = ViewerScreen(self, name="viewer")
        self.help_screen = HelpScreen(self, name="help")
        for s in (self.camera_screen, self.gallery_screen, self.viewer_screen, self.help_screen):
            self.sm.add_widget(s)

        photos = self.list_photos()
        if photos:
            self.camera_screen.thumb.set_image(os.path.join(self.photos_dir, photos[0]))
        Window.bind(on_keyboard=self._on_key)
        return self.sm

    # ---------------- مجوزها (اسلایدهای ۷ و ۸) ----------------
    def on_start(self):
        self.camera_screen.refresh_gps()
        request_permissions = None
        if platform == "android":
            try:
                from android.permissions import Permission, request_permissions
            except ImportError:
                pass     # اجرای مستقیم روی گوشی با Pydroid (ماژول android ندارد)
        if request_permissions is None:
            # کامپیوتر یا Pydroid: مجوز لازم نیست، مستقیم شروع می‌کنیم
            self.camera_screen.start_camera()
            self.gps.start()
            return
        request_permissions([Permission.CAMERA,
                             Permission.ACCESS_FINE_LOCATION,
                             Permission.ACCESS_COARSE_LOCATION],
                            self._on_permissions)

    @mainthread
    def _on_permissions(self, permissions, results):
        granted = dict(zip(permissions, results))
        if granted.get("android.permission.CAMERA"):
            self.camera_screen.start_camera()
        else:
            self.camera_screen.show_toast("بدون مجوز دوربین، عکس گرفتن ممکن نیست")
        if (granted.get("android.permission.ACCESS_FINE_LOCATION")
                or granted.get("android.permission.ACCESS_COARSE_LOCATION")):
            self.gps.start()
        else:
            self.gps.set_denied()

    # ---------------- چرخه‌ی عمر برنامه ----------------
    def on_pause(self):
        # وقتی برنامه به پس‌زمینه می‌رود GPS و دوربین را خاموش می‌کنیم (مصرف باتری)
        self.gps.stop()
        self.camera_screen.stop_camera()
        return True

    def on_resume(self):
        self.gps.start()
        self.camera_screen.resume_camera()

    def on_stop(self):
        self.gps.stop()

    # ---------------- ناوبری ----------------
    def go(self, name):
        self.sm.current = name

    def _on_key(self, window, key, *args):
        if key == 27 and self.sm.current != "camera":      # دکمه‌ی بازگشت اندروید / Esc
            self.go("gallery" if self.sm.current == "viewer" else "camera")
            return True
        return False

    def _gps_updated(self):
        self.camera_screen.refresh_gps()

    # ---------------- عکس‌ها ----------------
    def load_meta(self):
        try:
            with open(self.meta_path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def save_meta(self):
        with open(self.meta_path, "w", encoding="utf-8") as f:
            json.dump(self.meta, f, ensure_ascii=False, indent=2)

    def list_photos(self):
        """نام عکس‌ها، جدیدترین اول."""
        names = [n for n in os.listdir(self.photos_dir) if n.lower().endswith(".png")]
        return sorted(names, reverse=True)

    def new_photo_path(self):
        base = datetime.now().strftime("IMG_%Y%m%d_%H%M%S")
        name, i = base + ".png", 1
        while os.path.exists(os.path.join(self.photos_dir, name)):
            name = "%s_%d.png" % (base, i)
            i += 1
        return os.path.join(self.photos_dir, name), name

    def add_photo(self, name, info):
        self.meta[name] = info
        self.save_meta()

    def open_photo(self, name):
        self.viewer_screen.show(name)
        self.go("viewer")

    def delete_photo(self, name):
        try:
            os.remove(os.path.join(self.photos_dir, name))
        except OSError:
            pass
        self.meta.pop(name, None)
        self.save_meta()
        photos = self.list_photos()
        self.camera_screen.thumb.set_image(
            os.path.join(self.photos_dir, photos[0]) if photos else None)
        self.go("gallery")


if __name__ == "__main__":
    LenzyabApp().run()
