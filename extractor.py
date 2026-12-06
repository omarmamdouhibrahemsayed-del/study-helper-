"""
extractor.py
وحدة استخراج النصوص وتنظيفها من ملفات PDF (العربية والإنجليزية)
أو من النصوص المدخلة مباشرة.
"""

from pathlib import Path
import re
from pypdf import PdfReader


def normalize_extracted_text(raw_text: str) -> str:
    """
    ينظف النص المستخرج من المسافات الزائدة، والأسطر المكسورة غير المقصودة،
    ويحافظ على الفقرات والفواصل المنطقية.
    """
    if not raw_text:
        return ""

    # توحيد نهايات الأسطر
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")

    # إزالة الواصلات الناتجة عن تقسيم الكلمات الإنجليزية آخر السطر
    text = re.sub(r"([A-Za-z])-\s*\n\s*([A-Za-z])", r"\1\2", text)

    # معالجة الأسطر داخل الفقرة الواحدة
    lines = text.split("\n")
    cleaned_lines: list[str] = []
    paragraph_buffer: list[str] = []

    for line in lines:
        stripped = re.sub(r"[ \t]+", " ", line).strip()
        if not stripped:
            if paragraph_buffer:
                cleaned_lines.append(" ".join(paragraph_buffer))
                paragraph_buffer.clear()
        else:
            paragraph_buffer.append(stripped)

    if paragraph_buffer:
        cleaned_lines.append(" ".join(paragraph_buffer))

    # دمج الفقرات بفراغ سطر واحد منظم
    normalized = "\n\n".join(cleaned_lines)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized).strip()
    return normalized


def extract_text_from_pdf(pdf_path: str | Path) -> tuple[str, dict]:
    """
    يقرأ ملف PDF صفحة بصفحة ويعيد النص المدمج مع بيانات وصفية مفيدة.

    Returns:
        tuple[str, dict]: (النص المستخرج, معلومات الملف مثل عدد الصفحات والصفحات الفارغة)
    """
    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"الملف غير موجود: {path}")
    if path.suffix.lower() != ".pdf":
        raise ValueError("الملف المحدد ليس بصيغة PDF.")

    reader = PdfReader(str(path))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:
            raise PermissionError("ملف PDF محمي بكلمة مرور ولا يمكن قراءته.") from exc

    total_pages = len(reader.pages)
    empty_pages: list[int] = []
    page_chunks: list[str] = []

    for idx, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
        except Exception:
            page_text = ""

        cleaned_page = normalize_extracted_text(page_text)
        if not cleaned_page:
            empty_pages.append(idx)
        else:
            page_chunks.append(f"--- صفحة {idx} ---\n{cleaned_page}")

    full_text = "\n\n".join(page_chunks).strip()
    meta = {
        "file_name": path.name,
        "total_pages": total_pages,
        "extracted_pages": total_pages - len(empty_pages),
        "empty_pages": empty_pages,
        "char_count": len(full_text),
    }
    return full_text, meta


def prepare_source_text(direct_text: str, pdf_path: str | None = None) -> tuple[str, dict]:
    """
    يجهز النص النهائي إما من ملف PDF أو من مربع النص المباشر.
    يعطي الأولوية للنص المباشر إذا كتب المستخدم نصاً ولم يختر ملفاً، أو يدمجهما بوضوح.
    """
    clean_direct = normalize_extracted_text(direct_text)

    if pdf_path:
        pdf_text, meta = extract_text_from_pdf(pdf_path)
        if clean_direct and pdf_text:
            combined = f"{pdf_text}\n\n--- ملاحظات إضافية ---\n{clean_direct}"
            meta["source_type"] = "pdf+direct"
            meta["char_count"] = len(combined)
            return combined, meta
        if pdf_text:
            meta["source_type"] = "pdf"
            return pdf_text, meta
        if clean_direct:
            return clean_direct, {
                "file_name": Path(pdf_path).name,
                "total_pages": meta.get("total_pages", 0),
                "extracted_pages": 0,
                "empty_pages": meta.get("empty_pages", []),
                "char_count": len(clean_direct),
                "source_type": "direct_fallback",
            }
        raise ValueError(
            "لم يتم العثور على نص قابل للقراءة داخل ملف PDF. "
            "قد يكون الملف ممسوحاً ضوئياً (Scan) أو صوراً فقط."
        )

    if not clean_direct:
        raise ValueError("يرجى اختيار ملف PDF أو إدخال نص المحاضرة أولاً.")

    return clean_direct, {
        "file_name": "إدخال نص مباشر",
        "total_pages": 0,
        "extracted_pages": 0,
        "empty_pages": [],
        "char_count": len(clean_direct),
        "source_type": "direct",
    }