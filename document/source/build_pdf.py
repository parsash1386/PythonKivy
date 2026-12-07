# -*- coding: utf-8 -*-
"""
ساخت PDF مستند از فایل document.html با مرورگر Edge/Chrome (حالت headless).

مراحل:
  ۱. فهرست مطالب از تیترهای h1 و h2 ساخته می‌شود.
  ۲. یک بار PDF ساخته می‌شود تا شماره‌ی صفحه‌ی هر تیتر (از bookmarkهای PDF) پیدا شود.
  ۳. شماره‌ها در فهرست نوشته می‌شوند و PDF نهایی دوباره ساخته می‌شود.

دو نسخه ساخته می‌شود: رنگی (برای نمایش) و سیاه‌وسفید (برای چاپ، با کلاس bw روی body).

اجرا:  py -3.13 build_pdf.py
نیاز:  pymupdf  (py -3.13 -m pip install pymupdf)
"""
import os
import re
import subprocess
import sys

import fitz  # PyMuPDF

sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "document.html")
TMP_HTML = os.path.join(HERE, "_build.html")
TMP_PDF = os.path.join(HERE, "_build.pdf")
OUT_DIR = os.path.dirname(HERE)
OUTPUTS = [
    (False, os.path.join(OUT_DIR, "مستند پروژه لنزیاب.pdf")),
    (True, os.path.join(OUT_DIR, "مستند پروژه لنزیاب - نسخه چاپی سیاه سفید.pdf")),
]

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]

FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s).strip()


def headings(html):
    """فهرست (سطح، متن) همه‌ی تیترهای فصل و بخش."""
    items = []
    for m in re.finditer(r'<h1 class="chapter"><span class="num">(.*?)</span>(.*?)</h1>|<h2>(.*?)</h2>', html):
        if m.group(1):
            items.append((1, strip_tags(m.group(1)) + " — " + strip_tags(m.group(2))))
        else:
            items.append((2, strip_tags(m.group(3))))
    return items


def render(html_text):
    with open(TMP_HTML, "w", encoding="utf-8") as f:
        f.write(html_text)
    browser = next((b for b in BROWSERS if os.path.exists(b)), None)
    if browser is None:
        sys.exit("Edge یا Chrome پیدا نشد")
    url = "file:///" + TMP_HTML.replace("\\", "/")
    subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    "--generate-pdf-document-outline", "--virtual-time-budget=4000",
                    "--print-to-pdf=" + TMP_PDF, url],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def build(bw, out_pdf):
    with open(SRC, encoding="utf-8") as f:
        html = f.read()
    if bw:
        html = html.replace("<body>", '<body class="bw">', 1)
    items = headings(html)

    def toc_html(pages):
        rows = []
        for (level, text), page in zip(items, pages):
            cls = "ch" if level == 1 else "sec"
            rows.append('<li class="%s"><span>%s</span><span class="dots"></span>'
                        '<span class="pg">%s</span></li>' % (cls, text, str(page).translate(FA_DIGITS)))
        return "\n".join(rows)

    # مرحله‌ی اول: شماره‌ها موقت
    render(html.replace("<!--TOC-->", toc_html(["00"] * len(items))))
    doc = fitz.open(TMP_PDF)
    outline = doc.get_toc()       # [سطح, عنوان, صفحه]
    doc.close()
    titles = [(lvl, t.strip(), p) for lvl, t, p in outline]
    pages = []
    j = 0
    for level, text in items:
        # تیترها به همان ترتیب در bookmarkها هستند؛ اولین مورد هم‌سطح بعدی را برمی‌داریم
        while j < len(titles) and titles[j][0] != level:
            j += 1
        pages.append(titles[j][2] if j < len(titles) else "?")
        j += 1

    # مرحله‌ی دوم: PDF نهایی
    render(html.replace("<!--TOC-->", toc_html(pages)))
    doc = fitz.open(TMP_PDF)
    doc.set_metadata({"title": "مستند پروژه لنزیاب", "author": "", "subject": "دوربین و GPS در Kivy"})
    doc.save(out_pdf, garbage=3, deflate=True)
    n = len(doc)
    doc.close()
    os.remove(TMP_PDF)
    os.remove(TMP_HTML)
    print("pages:", n)
    print("saved:", out_pdf)


if __name__ == "__main__":
    for bw, out_pdf in OUTPUTS:
        build(bw, out_pdf)
