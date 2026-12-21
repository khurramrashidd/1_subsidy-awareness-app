"""Checklist PDF: chosen schemes with what you get, documents (tick boxes),
steps and official links, plus one combined document list.

fpdf2 + HarfBuzz shaping with Noto fonts, so Hindi and right-to-left Urdu
print correctly on every computer."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from fpdf import FPDF

from . import APP_NAME, APP_URL, COMPANY, FONTS, STATIC, data, eligibility
from .i18n import t

NAVY = (15, 71, 132)
AMBER = (242, 169, 59)
INK = (20, 35, 31)
MUTED = (91, 107, 122)
FONT_FILES = {
    "Latin": ("NotoSans-Regular.ttf", "NotoSans-Bold.ttf"),
    "Deva": ("NotoSansDevanagari-Regular.ttf", "NotoSansDevanagari-Bold.ttf"),
    "Arab": ("NotoNaskhArabic-Regular.ttf", "NotoNaskhArabic-Bold.ttf"),
}


def has_arabic(text: str) -> bool:
    return any("؀" <= ch <= "ۿ" or "ﭐ" <= ch <= "﻿" for ch in text or "")


def family(text: str, lang: str) -> str:
    if has_arabic(text):
        return "Arab"
    if any("ऀ" <= ch <= "ॿ" for ch in text or ""):
        return "Deva"
    return "Latin"


class Doc(FPDF):
    def __init__(self, lang: str):
        super().__init__(unit="mm", format="A4")
        self.lang = lang
        for fam, (reg, bold) in FONT_FILES.items():
            self.add_font(fam, "", str(FONTS / reg))
            self.add_font(fam, "B", str(FONTS / bold))
        self.set_fallback_fonts(["Latin", "Deva", "Arab"], exact_match=False)
        self.set_auto_page_break(True, margin=18)
        self.set_margins(16, 16, 16)
        self.alias_nb_pages()

    def para(self, text: str, size: float = 10, bold: bool = False, color=INK, h: float | None = None, indent: float = 0):
        rtl = has_arabic(text)
        self.set_text_shaping(True, direction="rtl" if rtl else "ltr")
        self.set_font(family(text, self.lang), "B" if bold else "", size)
        self.set_text_color(*color)
        self.set_x(self.l_margin + (0 if rtl else indent))
        self.multi_cell(self.epw - indent, h or size * 0.5, text, align="R" if rtl else "L",
                        new_x="LMARGIN", new_y="NEXT")

    def kv(self, label: str, value: str, size: float = 9, color=INK, h: float = 4.8):
        """'Label: value' on one line; for Urdu the label gets its own right-to-left line, so English
        links, numbers and dates are not reversed."""
        if has_arabic(label) and not has_arabic(value):
            self.para(label, size, bold=True, color=color, h=h)
            self.para(value, size, color=color, h=h, indent=2)
        else:
            self.para(f"{label}: {value}", size, color=color, h=h)

    def checkbox_line(self, text: str, size: float = 10):
        rtl = has_arabic(text)
        y = self.get_y()
        box_x = self.l_margin + self.epw - 4 if rtl else self.l_margin + 2
        self.set_draw_color(*NAVY)
        self.set_line_width(0.3)
        self.rect(box_x, y + 1.0, 3.4, 3.4)
        self.set_text_shaping(True, direction="rtl" if rtl else "ltr")
        self.set_font(family(text, self.lang), "", size)
        self.set_text_color(*INK)
        if rtl:
            self.set_x(self.l_margin)
            self.multi_cell(self.epw - 7, 5.4, text, align="R", new_x="LMARGIN", new_y="NEXT")
        else:
            self.set_x(self.l_margin + 8)
            self.multi_cell(self.epw - 8, 5.4, text, align="L", new_x="LMARGIN", new_y="NEXT")

    def header(self):
        self.set_fill_color(*NAVY)
        self.rect(0, 0, self.w, 4, "F")
        self.set_fill_color(*AMBER)
        self.rect(0, 4, self.w, 0.8, "F")

    def footer(self):
        self.set_y(-12)
        self.set_text_shaping(True, direction="ltr")
        self.set_font("Latin", "", 7.5)
        self.set_text_color(*MUTED)
        self.cell(0, 4, f"{APP_NAME} by {COMPANY['name']}  |  {APP_URL}  |  Not a government website; confirm on the "
                        f"official portal.  |  {self.page_no()}/{{nb}}", align="C")


def today() -> str:
    return datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y")


def checklist(schemes: list[dict], lang: str = "en") -> bytes:
    pdf = Doc(lang)
    pdf.add_page()
    logo = STATIC / "img" / "icon-192.png"
    if logo.exists():
        pdf.image(str(logo), x=pdf.l_margin, y=10, w=15, h=15)
    pdf.set_xy(pdf.l_margin + 19, 11)
    pdf.set_text_shaping(True, direction="ltr")
    pdf.set_font("Latin", "B", 16)
    pdf.set_text_color(*NAVY)
    pdf.cell(0, 7, APP_NAME, new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(pdf.l_margin + 19)
    pdf.set_font("Latin", "", 8.5)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 5, f"{COMPANY['name']}  |  {COMPANY['tagline']}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)
    pdf.para(t("pdf_title", lang), 15, bold=True, color=INK, h=8)
    pdf.para(t("pdf_made", lang, d=today()), 9, color=MUTED, h=5)
    pdf.ln(2)
    pdf.para(t("fraud_warning", lang), 8.5, color=(150, 60, 20), h=4.6)
    pdf.ln(3)

    for i, s in enumerate(schemes, 1):
        if pdf.get_y() > pdf.h - 60:
            pdf.add_page()
        pdf.set_draw_color(*AMBER)
        pdf.set_line_width(0.6)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + pdf.epw, pdf.get_y())
        pdf.ln(2)
        pdf.para(f"{i}. {data.tr(s, 'name', lang)}", 12.5, bold=True, color=NAVY, h=6.4)
        pdf.para(data.tr(s, "short", lang), 9.5, color=MUTED, h=5)
        pdf.ln(1)
        pdf.para(t("sec_benefit", lang), 9.5, bold=True, h=5)
        pdf.para(s["benefit"], 9.5, h=4.9, indent=2)
        pdf.para(t("sec_who", lang), 9.5, bold=True, h=5)
        pdf.para(s["who"], 9.5, h=4.9, indent=2)
        if s.get("note"):
            pdf.kv(t("sec_note", lang), s["note"], 9, color=(150, 60, 20), h=4.7)
        if s.get("documents"):
            pdf.para(t("sec_documents", lang), 9.5, bold=True, h=5)
            for d in s["documents"]:
                pdf.checkbox_line(t(f"doc_{d}", lang), 9.5)
        pdf.para(t("sec_steps", lang), 9.5, bold=True, h=5)
        for n, step in enumerate(s["steps"], 1):
            pdf.para(f"{n}. {step}", 9.5, h=4.9, indent=2)
        pdf.kv(t("pdf_link", lang), s.get("apply_link") or s["official_link"], 9, color=NAVY)
        if s.get("helpline"):
            pdf.kv(t("helpline", lang), s["helpline"], 9, color=NAVY)
        pdf.kv(t("last_checked", lang), s["checked"], 8, color=MUTED, h=4.4)
        pdf.ln(3)

    docs = eligibility.documents(schemes)
    if docs:
        if pdf.get_y() > pdf.h - 50:
            pdf.add_page()
        pdf.set_draw_color(*NAVY)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + pdf.epw, pdf.get_y())
        pdf.ln(2)
        pdf.para(t("pdf_all_docs", lang), 12, bold=True, color=NAVY, h=6.4)
        for d, n in docs:
            pdf.checkbox_line(f"{t(f'doc_{d}', lang)}  ({t('needs_n', lang, n=n)})", 9.5)
    pdf.ln(3)
    pdf.para(t("disclaimer", lang), 8, color=MUTED, h=4.3)
    return bytes(pdf.output())
