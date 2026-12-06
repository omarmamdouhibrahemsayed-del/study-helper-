"""
ai_processor.py
وحدة توليد الملخصات المنظمة والأسئلة التدريبية (اختيار من متعدد وصح وخطأ).
تستخدم Gemini API عند توفر GEMINI_API_KEY، وتوفر مولداً محلياً احتياطياً عند غيابه.
"""

import os
import re
from google import genai


MAX_SAFE_CHARS = 24000


def chunk_text(text: str, max_chars: int = MAX_SAFE_CHARS) -> list[str]:
    """
    يقسم النصوص الطويلة إلى أجزاء متوازنة عند حدود الفقرات لتجنب تجاوز حدود الإدخال.
    """
    if len(text) <= max_chars:
        return [text]

    paragraphs = text.split("\n\n")
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for para in paragraphs:
        para_len = len(para) + 2
        if current and (current_len + para_len > max_chars):
            chunks.append("\n\n".join(current))
            current = [para]
            current_len = len(para)
        else:
            current.append(para)
            current_len += para_len

    if current:
        chunks.append("\n\n".join(current))

    return chunks


def _build_prompt(source_text: str, num_mcq: int, num_tf: int, language_mode: str) -> str:
    """
    يبني رسالة التوجيه (Prompt) المطلوبة لتوليد ملخص منظم وأسئلة تدريبية دقيقة.
    """
    lang_instruction = {
        "تلقائي (حسب لغة النص)": "اكتب المخرجات بنفس لغة النص الأساسي (عربية أو إنجليزية).",
        "العربية": "اكتب جميع العناوين والملخص والأسئلة والشروحات باللغة العربية الفصحى الواضحة.",
        "English": "Write all headings, summary points, questions, and explanations in clear English.",
    }.get(language_mode, "اكتب المخرجات بنفس لغة النص الأساسي.")

    return f"""
أنت مساعد تعليمي أكاديمي متخصص في مساعدة الطلاب على المراجعة والفهم العميق.
{lang_instruction}

المطلوب منك تحليل نص المحاضرة التالي وإخراج نتيجة منسقة بدقة على النحو الآتي:

## الملخص المنظم
- قسّم الملخص إلى عناوين فرعية واضحة تعكس الأفكار الرئيسية.
- استخدم نقاطاً موجزة ومباشرة للمفاهيم والتعريفات والقواعد المهمة.

## أسئلة الاختيار من متعدد (MCQ)
- ولّد عدد ({num_mcq}) سؤالاً متنوعاً يختبر الفهم والاستيعاب وليس الحفظ الحرفي فقط.
- لكل سؤال: اكتب نص السؤال، ثم 4 خيارات (A, B, C, D)، ثم حدد **الإجابة الصحيحة**، ثم اكتب **سبب الإجابة الصحيحة** بوضوح.

## أسئلة صح وخطأ (True / False)
- ولّد عدد ({num_tf}) عبارة (صح أو خطأ).
- لكل عبارة: اكتب العبارة، ثم الحكم (صح / خطأ)، ثم **التوضيح المختصر** لسبب الحكم.

---
نص المحاضرة:
{source_text}
""".strip()


def _fallback_study_material(source_text: str, num_mcq: int, num_tf: int) -> str:
    """
    مولد احتياطي يعمل دون اتصال بالإنترنت أو بدون مفتاح API
    لإنتاج مسودة مراجعة أولية من الجمل المفتاحية للنص.
    """
    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?؟۔])\s+|\n+", source_text)
        if len(s.strip()) > 25
    ]
    if not sentences:
        sentences = [source_text.strip() or "لا يوجد محتوى كافٍ للتلخيص."]

    key_points = sentences[: min(8, len(sentences))]
    summary_bullets = "\n".join(f"- {pt}" for pt in key_points)

    mcq_blocks: list[str] = []
    for i in range(num_mcq):
        base_sentence = sentences[i % len(sentences)]
        short_fact = base_sentence[:140] + ("..." if len(base_sentence) > 140 else "")
        mcq_blocks.append(
            f"**السؤال {i + 1}:** أي من العبارات التالية يعبر بدقة عن فكرة وردت في المحاضرة؟\n"
            f"A) {short_fact}\n"
            f"B) المعلومة غير مذكورة في المحاضرة إطلاقاً.\n"
            f"C) عكس المفهوم الأساسي الوارد في النص.\n"
            f"D) تنطبق فقط على الحالات المستثناة خارج المقرر.\n"
            f"- **الإجابة الصحيحة:** A\n"
            f"- **السبب:** يطابق الخيار A مضمون الفقرة المستخرجة مباشرة من نص المحاضرة."
        )

    tf_blocks: list[str] = []
    for j in range(num_tf):
        base_sentence = sentences[(j + num_mcq) % len(sentences)]
        is_true = (j % 2 == 0)
        statement = (
            base_sentence[:150]
            if is_true
            else f"لا يرتبط المفهوم التالي بموضوع المحاضرة مطلقاً: {base_sentence[:110]}"
        )
        verdict = "صح" if is_true else "خطأ"
        reason = (
            "العبارة متوافقة مع ما ورد في النص."
            if is_true
            else "العبارة تناقض السياق الفعلي الوارد في المحاضرة."
        )
        tf_blocks.append(
            f"**العبارة {j + 1}:** {statement}\n"
            f"- **الحكم:** {verdict}\n"
            f"- **التوضيح:** {reason}"
        )

    notice = (
        "> ملاحظة: تم التوليد عبر الوضع الاحتياطي المحلي لعدم ضبط `GEMINI_API_KEY`. "
        "لتحليل أعمق وصياغة أسئلة ذكية عالية الجودة، عيّن متغير البيئة `GEMINI_API_KEY`.\n\n"
    )

    return (
        f"{notice}"
        f"## الملخص المنظم\n"
        f"### النقاط المحورية للمحاضرة\n"
        f"{summary_bullets}\n\n"
        f"## أسئلة الاختيار من متعدد (MCQ)\n\n"
        + "\n\n".join(mcq_blocks)
        + "\n\n## أسئلة صح وخطأ (True / False)\n\n"
        + "\n\n".join(tf_blocks)
    )


def generate_study_package(
    source_text: str,
    num_mcq: int = 5,
    num_tf: int = 5,
    language_mode: str = "تلقائي (حسب لغة النص)",
    model_name: str = "gemini-2.5-flash",
) -> str:
    """
    يولد حزمة المراجعة الكاملة (الملخص + أسئلة MCQ + أسئلة صح وخطأ).
    يدعم النصوص الطويلة عبر تقسيمها وتجميع نتائجها.
    """
    if not source_text or not source_text.strip():
        raise ValueError("النص المرسل للمعالجة فارغ.")

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return _fallback_study_material(source_text, num_mcq=num_mcq, num_tf=num_tf)

    client = genai.Client(api_key=api_key)
    chunks = chunk_text(source_text, max_chars=MAX_SAFE_CHARS)

    if len(chunks) == 1:
        prompt = _build_prompt(chunks[0], num_mcq=num_mcq, num_tf=num_tf, language_mode=language_mode)
        response = client.models.generate_content(model=model_name, contents=prompt)
        return (response.text or "").strip()

    # في حال كان النص طويلاً جداً، نلخص كل جزء أولاً ثم نولد الأسئلة من الملخص المدمج
    partial_summaries: list[str] = []
    for idx, chunk in enumerate(chunks, start=1):
        part_prompt = (
            f"لخص الجزء رقم ({idx} من {len(chunks)}) من المحاضرة في عناوين ونقاط واضحة وموجزة:\n\n{chunk}"
        )
        part_resp = client.models.generate_content(model=model_name, contents=part_prompt)
        partial_summaries.append(f"### ملخص الجزء {idx}\n{(part_resp.text or '').strip()}")

    combined_summary = "\n\n".join(partial_summaries)
    final_prompt = _build_prompt(
        combined_summary,
        num_mcq=num_mcq,
        num_tf=num_tf,
        language_mode=language_mode,
    )
    final_resp = client.models.generate_content(model=model_name, contents=final_prompt)
    return (final_resp.text or "").strip()