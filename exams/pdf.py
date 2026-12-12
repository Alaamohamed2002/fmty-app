"""The two files a teacher downloads: the paper, and the answer key.

The paper never contains an answer. The key does. Both are real PDFs with real text
inside, made here on the server with reportlab; the Arabic is reshaped and reordered
so it reads right-to-left in any viewer.

One thing this needs: an Arabic font file. It looks for one in this order:
``settings.FMTY_PDF_FONT``, ``<repo>/static/fonts/NotoSansArabic-Regular.ttf``, then a
few common system paths. If none is there, the download answers with a clear message
instead of a broken file.
"""
import io
import os
from functools import lru_cache

from django.conf import settings
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FONT_NAME = "FMTYArabic"
FONT_BOLD = "FMTYArabicBold"
ARABIC_INDIC = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

KIND_LABEL = {
    "ar": {"mcq": "اختيار من متعدد", "tf": "صح أو غلط", "fill": "أكمل الفراغ"},
    "en": {"mcq": "Multiple choice", "tf": "True or false", "fill": "Fill in the blank"},
}
LEVEL_LABEL = {
    "ar": {"easy": "سهل", "medium": "متوسط", "hard": "صعب"},
    "en": {"easy": "Easy", "medium": "Medium", "hard": "Hard"},
}
TRUE_FALSE = {"ar": {"true": "صح", "false": "غلط"}, "en": {"true": "True", "false": "False"}}
LETTERS = {
    "ar": ("أ", "ب", "ج", "د"),
    "en": ("A", "B", "C", "D"),
}
WORDS = {
    "ar": {
        "paper": "ورقة الأسئلة",
        "key": "نموذج الإجابة",
        "name": "الاسم: ..................................",
        "date": "التاريخ: ..........................",
        "questions": "عدد الأسئلة",
        "level": "المستوى",
        "answer": "الإجابة",
        "note": "الأسئلة متولّدة من نص الدرس على السيرفر بتاعنا، ومراجعة المدرس هي اللي تعتمدها.",
    },
    "en": {
        "paper": "Question paper",
        "key": "Answer key",
        "name": "Name: ..................................",
        "date": "Date: ..........................",
        "questions": "Questions",
        "level": "Level",
        "answer": "Answer",
        "note": "Questions are generated from the lesson text on our own server; the teacher's review approves them.",
    },
}


class PdfUnavailable(Exception):
    code = "pdf_unavailable"
    message = "تنزيل الـPDF مش متوفر على السيرفر ده، لأن ملف الخط العربي مش موجود."


def _font_candidates():
    configured = getattr(settings, "FMTY_PDF_FONT", "") or os.environ.get("FMTY_PDF_FONT", "")
    base = str(settings.BASE_DIR)
    return [
        configured,
        os.path.join(base, "static", "fonts", "DejaVuSans.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        os.path.join(base, "static", "fonts", "NotoSansArabic-Regular.ttf"),
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
        "/Library/Fonts/Arial Unicode.ttf",
        "C:\\Windows\\Fonts\\tahoma.ttf",
    ]


# The page needs Arabic letters and the Latin letters, digits and marks around them
# (the FMTY mark, "____", "أ)", numbers). A font missing any of these prints boxes.
NEEDED = "FMTY_()[]·0123456789" + "صحغلطأبجد" + "".join(
    chr(code) for code in range(0xFB50, 0xFBFF)
)


def _covers(path):
    """Does this font file have every character the page needs?"""
    try:
        face = TTFont("probe", path).face
    except Exception:
        return False
    return all(ord(char) in face.charToGlyph for char in NEEDED)


@lru_cache(maxsize=1)
def _register_fonts():
    existing = [path for path in _font_candidates() if path and os.path.exists(path)]
    if not existing:
        raise PdfUnavailable()
    regular = next((path for path in existing if _covers(path)), existing[0])
    pdfmetrics.registerFont(TTFont(FONT_NAME, regular))
    bold_path = regular.replace("Regular", "Bold")
    if bold_path != regular and os.path.exists(bold_path):
        pdfmetrics.registerFont(TTFont(FONT_BOLD, bold_path))
    else:
        pdfmetrics.registerFont(TTFont(FONT_BOLD, regular))
    return regular


def available():
    try:
        _register_fonts()
    except PdfUnavailable:
        return False
    return True


def _shape(text, language):
    text = str(text or "")
    if language == "en":
        return text
    import arabic_reshaper
    from bidi.algorithm import get_display

    return get_display(arabic_reshaper.reshape(text))


def _escape(text):
    return (
        str(text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _numbers(text, language):
    text = str(text)
    return text.translate(ARABIC_INDIC) if language == "ar" else text


def _para(text, language, size=11.5, bold=False, indent=0, space_after=4):
    style = ParagraphStyle(
        name=f"fmty-{size}-{bold}-{indent}",
        fontName=FONT_BOLD if bold else FONT_NAME,
        fontSize=size,
        leading=size * 1.75,
        alignment=TA_RIGHT,
        wordWrap="RTL",
        rightIndent=0,
        leftIndent=0,
        spaceAfter=space_after,
    )
    shaped = _shape(text, language)
    return Paragraph(_escape(shaped), style)


def _wrapped(text, language, size, bold=False, space_after=3, width=174 * mm - 12 * mm):
    """Break the line here, not in reportlab.

    Reportlab wraps a reshaped Arabic line from the wrong end, which puts the start of
    the sentence on the second line. Measuring each line ourselves keeps the reading
    order right.
    """
    font = FONT_BOLD if bold else FONT_NAME
    words = str(text or "").split()
    lines, current = [], ""
    for word in words:
        candidate = (current + " " + word).strip()
        if current and pdfmetrics.stringWidth(_shape(candidate, language), font, size) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return [
        _para(line, language, size=size, bold=bold, space_after=space_after if index == len(lines) - 1 else 1)
        for index, line in enumerate(lines)
    ]


def _answer_text(question, language):
    if question.kind == "tf":
        return TRUE_FALSE[language].get(question.answer, question.answer)
    return question.answer


def build_pdf(exam, questions, include_answers):
    """Return the PDF bytes for one exam."""
    _register_fonts()
    language = "en" if exam.language == "en" else "ar"
    words = WORDS[language]
    labels = KIND_LABEL[language]

    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=exam.title,
        author="FMTY",
    )
    story = []
    heading = f"{exam.title}"
    story.append(_para("FMTY", language, size=10, bold=True, space_after=2))
    story.extend(
        _wrapped(
            f"{words['key'] if include_answers else words['paper']} — {heading}",
            language,
            size=17,
            bold=True,
            space_after=6,
        )
    )
    meta_bits = [
        f"{words['questions']}: {_numbers(exam.question_count, language)}",
        f"{words['level']}: {LEVEL_LABEL[language][exam.difficulty]}",
    ]
    story.append(_para(" · ".join(meta_bits), language, size=10, space_after=4))
    story.append(_para(f"{words['name']}    {words['date']}", language, size=10, space_after=10))
    story.append(Spacer(1, 4))

    for question in questions:
        number = _numbers(question.position, language)
        kind = labels[question.kind]
        body = _wrapped(question.prompt, language, size=12, bold=True, space_after=3)
        if question.kind == "mcq":
            for letter, option in zip(LETTERS[language], question.options):
                body.append(_para(f"{letter}) {option}", language, size=11.5, indent=8, space_after=2))
        elif question.kind == "tf":
            body.append(
                _para(
                    f"(    ) {TRUE_FALSE[language]['true']}        (    ) {TRUE_FALSE[language]['false']}",
                    language,
                    size=11,
                    indent=8,
                    space_after=2,
                )
            )
        if include_answers:
            body.append(
                _para(
                    f"{words['answer']}: {_answer_text(question, language)}",
                    language,
                    size=11,
                    bold=True,
                    indent=8,
                    space_after=2,
                )
            )
            body.append(_para(kind, language, size=8.5, space_after=8))
        # the number sits in its own cell, so it can never drift into the sentence
        row = Table(
            [[body, _para(f"{number}.", language, size=12, bold=True, space_after=0)]],
            colWidths=[None, 12 * mm],
        )
        row.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6 if not include_answers else 2),
                ]
            )
        )
        story.append(KeepTogether([row]))

    story.append(Spacer(1, 8))
    story.append(_para(words["note"], language, size=8.5, space_after=0))

    document.build(story)
    return buffer.getvalue()
