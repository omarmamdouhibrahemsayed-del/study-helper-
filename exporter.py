"""
exporter.py
وحدة تصدير الملخص والأسئلة التدريبية إلى ملفات TXT أو Markdown أو PDF.
"""

from pathlib import Path
import re
from fpdf import FPDF


def _strip_markdown_for_txt(md_text: str) -> str:
    """
    يحول تنسيق Markdown البسيط إلى نص عادي مقروء لملفات TXT.
    """
    text = re.sub(r"^#{1,6}\s*", "", md_text, flags=re.MULTILINE)
    text = text.replace("**", "").replace("__", "")
    text = re.sub(r"`([^`]+)`", r"\1", text)
    return text.strip()


def export_to_txt(content: str, output_path: str | Path) -> Path:
    """
    يحفظ المحتوى كملف نصي بترميز UTF-8.
    """
    path = Path(output_path)
    if path.suffix.lower() != ".txt":
        path = path.with_suffix(".txt")

    plain_text = _strip_markdown_for_txt(content)
    path.write_text(plain_text, encoding="utf-8")
    return path


def export_to_markdown(content: str, output_path: str | Path, title: str = "StudyHelper Notes") -> Path:
    """
    يحفظ المحتوى كملف Markdown منظم.
    """
    path = Path(output_path)
    if path.suffix.lower() != ".md":
        path = path.with_suffix(".md")

    formatted = f"# {title}\n\n{content.strip()}\n"
    path.write_text(formatted, encoding="utf-8")
    return path


def _find_unicode_font() -> str | None:
    """
    يبحث عن خط يدعم العربية والرموز في نظام التشغيل لتوليد ملف PDF سليم.
    """
    candidate_paths = [
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/tahoma.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    ]
    for font_path in candidate_paths:
        if Path(font_path).exists():
            return font_path
    return None


def export_to_pdf(content: str, output_path: str | Path, title: str = "StudyHelper Summary & Quiz") -> Path:
    """
    يصدر الملخص والأسئلة إلى ملف PDF.
    يستخدم خطاً داعماً لليونيكود عند توفره، ويعود إلى الترميز الأساسي إذا لم يتوفر خط خارجي.
    """
    path = Path(output_path)
    if path.suffix.lower() != ".pdf":
        path = path.with_suffix(".pdf")

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    font_file = _find_unicode_font()
    if font_file:
        pdf.add_font("StudyFont", "", font_file)
        pdf.set_font("StudyFont", size=14)
        pdf.cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
        pdf.set_font("StudyFont", size=11)
        clean_body = _strip_markdown_for_txt(content)
        for line in clean_body.splitlines():
            if not line.strip():
                pdf.ln(3)
            else:
                pdf.multi_cell(0, 7, line)
    else:
        # خط أساسي للمحتوى الإنجليزي عند غياب خط عربي/يونيكود على النظام
        pdf.set_font("Helvetica", style="B", size=14)
        safe_title = title.encode("latin-1", "replace").decode("latin-1")
        pdf.cell(0, 10, safe_title, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
        pdf.set_font("Helvetica", size=11)
        clean_body = _strip_markdown_for_txt(content)
        safe_body = clean_body.encode("latin-1", "replace").decode("latin-1")
        pdf.multi_cell(0, 7, safe_body)

    pdf.output(str(path))
    return path