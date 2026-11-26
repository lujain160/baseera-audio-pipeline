"""إنشاء تقرير PDF غير تشخيصي من نتيجة تحليل متاحة.

ملاحظات تنفيذية:
* الخط العربي المرفق ``DejaVuSans`` (رخصة حرة) مضمَّن داخل الوحدة، ويمكن تجاوز
  مساره بـ ``REPORT_FONT_PATH``.
* التقرير يوضّح في كل صفحة أنه ملخص آلي غير تشخيصي.
* أي فشل (خط مفقود، بيانات ناقصة، خطأ في المكتبة) يتحول إلى
  ``ReportGenerationError`` برسالة عربية واضحة.
"""

from __future__ import annotations

import io
import logging
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from ..config import Settings
from ..errors import ReportGenerationError
from ..schemas import AnalyzeFeaturesResponse, SignalBand
from .arabic_text import shape

logger = logging.getLogger(__name__)

_FONT_REGISTRY: dict[str, str] = {}

_BAND_LABELS = {
    SignalBand.low: "منخفض",
    SignalBand.moderate: "متوسط",
    SignalBand.high: "مرتفع",
    SignalBand.indeterminate: "غير حاسم",
}

_INK = colors.HexColor("#1F2933")
_MUTED = colors.HexColor("#5B6770")
_ACCENT = colors.HexColor("#0F5E6E")
_RULE = colors.HexColor("#D3DCE3")


def _register_fonts(settings: Settings) -> tuple[str, str]:
    """يسجّل الخط العادي والعريض ويعيد أسماءهما في ReportLab."""
    regular_path = Path(settings.report_font_path)
    if not regular_path.is_file():
        logger.error("report_font_missing")
        raise ReportGenerationError(
            "ملف الخط العربي المطلوب لتوليد التقرير غير موجود.",
            hint_ar="اضبط REPORT_FONT_PATH على مسار خط TTF يدعم العربية.",
        )

    bold_path = regular_path.with_name(regular_path.stem + "-Bold.ttf")
    regular_name = f"ReportArabic-{abs(hash(str(regular_path.resolve())))}"
    bold_name = f"ReportArabicBold-{abs(hash(str(bold_path.resolve())))}"

    try:
        if regular_name not in _FONT_REGISTRY:
            pdfmetrics.registerFont(TTFont(regular_name, str(regular_path)))
            _FONT_REGISTRY[regular_name] = str(regular_path)
        if bold_path.is_file() and bold_name not in _FONT_REGISTRY:
            pdfmetrics.registerFont(TTFont(bold_name, str(bold_path)))
            _FONT_REGISTRY[bold_name] = str(bold_path)
    except Exception as exc:  # noqa: BLE001
        logger.error("report_font_registration_failed type=%s", type(exc).__name__)
        raise ReportGenerationError(
            "تعذّر تحميل خط التقرير؛ تأكد من أن الملف خط TTF صالح."
        ) from exc

    return regular_name, bold_name if bold_path.is_file() else regular_name


def _styles(regular: str, bold: str) -> dict[str, ParagraphStyle]:
    base = ParagraphStyle(
        "report-body",
        fontName=regular,
        fontSize=10.5,
        leading=17,
        alignment=TA_RIGHT,
        textColor=_INK,
        spaceAfter=4,
    )
    return {
        "title": ParagraphStyle(
            "report-title",
            parent=base,
            fontName=bold,
            fontSize=17,
            leading=24,
            textColor=_ACCENT,
            spaceAfter=2,
        ),
        "subtitle": ParagraphStyle(
            "report-subtitle", parent=base, fontSize=9.5, textColor=_MUTED
        ),
        "heading": ParagraphStyle(
            "report-heading",
            parent=base,
            fontName=bold,
            fontSize=12.5,
            leading=19,
            textColor=_ACCENT,
            spaceBefore=10,
            spaceAfter=4,
        ),
        "body": base,
        "bullet": ParagraphStyle("report-bullet", parent=base, rightIndent=0, spaceAfter=0),
        "bullet_mark": ParagraphStyle(
            "report-bullet-mark", parent=base, fontSize=10.5, leading=17, spaceAfter=0
        ),
        "meta": ParagraphStyle(
            "report-meta", parent=base, fontSize=9.5, leading=15, textColor=_INK
        ),
        "small": ParagraphStyle(
            "report-small", parent=base, fontSize=8.5, leading=13, textColor=_MUTED
        ),
    }


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(shape(text), style)


def _bullets(items: list[str], styles: dict[str, ParagraphStyle]) -> list:
    """بنود بنقطة مثبّتة على الحد الأيمن، في جدول من عمودين بلا إطار.

    الجدول يمنع انتقال علامة النقطة إلى سطر جديد عند التفاف النص (مشكلة شائعة
    عند إضافة العلامة كنص في نهاية سلسلة عربية معكوسة).
    """
    if not items:
        return []
    rows = [[_p(item, styles["bullet"]), _p("\u2022", styles["bullet_mark"])] for item in items]
    table = Table(rows, colWidths=[167 * mm, 7 * mm])
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return [table]


def _section(title: str, flowables: list, styles: dict[str, ParagraphStyle]) -> KeepTogether:
    """يُبقي عنوان القسم مع بنوده في صفحة واحدة قدر الإمكان."""
    return KeepTogether([_p(title, styles["heading"]), *flowables])


def _pdf_filename(analysis_id: str) -> str:
    safe = "".join(ch for ch in analysis_id if ch.isalnum() or ch in "-_")[:32] or "analysis"
    return f"voice-analysis-report-{safe}.pdf"


def build_report_pdf(record: AnalyzeFeaturesResponse, settings: Settings) -> tuple[bytes, str]:
    """يبني التقرير ويعيد ``(bytes, filename)``.

    :raises ReportGenerationError: عند تعذر إنشاء الملف بأي سبب.
    """
    regular, bold = _register_fonts(settings)
    styles = _styles(regular, bold)

    buffer = io.BytesIO()
    try:
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=18 * mm,
            leftMargin=18 * mm,
            topMargin=16 * mm,
            bottomMargin=20 * mm,
            title="Voice analysis report (non-diagnostic)",
            author=settings.report_organization,
            subject="Automated non-diagnostic voice analysis summary",
        )
        story = _build_story(record, settings, styles)
    except ReportGenerationError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.error("report_build_failed type=%s", type(exc).__name__)
        raise ReportGenerationError() from exc

    def _footer(canvas, _doc) -> None:
        canvas.saveState()
        canvas.setStrokeColor(_RULE)
        canvas.setLineWidth(0.5)
        canvas.line(18 * mm, 15 * mm, A4[0] - 18 * mm, 15 * mm)
        canvas.setFont(regular, 8)
        canvas.setFillColor(_MUTED)
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, shape(settings.report_footer_note))
        canvas.drawString(18 * mm, 10 * mm, f"Page {canvas.getPageNumber()}")
        canvas.restoreState()

    try:
        doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    except Exception as exc:  # noqa: BLE001
        logger.error("report_render_failed type=%s", type(exc).__name__)
        raise ReportGenerationError() from exc

    payload = buffer.getvalue()
    buffer.close()
    if not payload.startswith(b"%PDF"):
        logger.error("report_generation_produced_invalid_output")
        raise ReportGenerationError("الناتج ليس ملف PDF صالحًا.")

    return payload, _pdf_filename(record.analysis_id)


def _build_story(
    record: AnalyzeFeaturesResponse, settings: Settings, styles: dict[str, ParagraphStyle]
) -> list:
    interpretation = record.interpretation
    band_label = _BAND_LABELS.get(record.signal.band, "غير حاسم")
    created = _format_dt(record.created_at)
    generated = _format_dt(datetime.now(timezone.utc))

    story: list = [
        _p(settings.report_organization, styles["subtitle"]),
        _p("تقرير تحليل صوتي — ملخص غير تشخيصي", styles["title"]),
        HRFlowable(width="100%", thickness=1.2, color=_ACCENT, spaceBefore=4, spaceAfter=8),
    ]

    meta_rows = [
        ("معرّف التحليل", record.analysis_id),
        ("تاريخ التحليل (UTC)", created),
        ("تاريخ إصدار التقرير (UTC)", generated),
        ("نموذج التحليل", f"{record.model.name} — {record.model.version}"),
        (
            "التصنيف العام (غير تشخيصي)",
            f"{band_label} ({record.signal.score:.2f} من 1)",
        ),
        (
            "طبيعة النتيجة",
            "محاكاة توضيحية (ليست تحليلًا إنتاجيًا)"
            if record.model.simulated
            else "قراءة آلية من نموذج التحليل",
        ),
        (
            "الأساس المرجعي",
            interpretation.evidence.retriever
            if interpretation.evidence_available
            else "غير مهيأ / لا مراجع مسترجعة",
        ),
    ]
    meta_data = [
        [_p(value, styles["meta"]), _p(label, styles["meta"])] for label, value in meta_rows
    ]
    meta_table = Table(meta_data, colWidths=[118 * mm, 56 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("LINEBELOW", (0, 0), (-1, -2), 0.4, _RULE),
                ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#F4F7F9")),
            ]
        )
    )
    story.append(meta_table)

    story.append(_p("الملخص", styles["heading"]))
    story.append(_p(interpretation.summary_ar, styles["body"]))

    # إخلاء المسؤولية يُعرض مبكرًا وبشكل بارز قبل بقية التفاصيل.
    disclaimer_box = Table(
        [[_p(interpretation.disclaimer_ar, styles["body"])]],
        colWidths=[174 * mm],
    )
    disclaimer_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFF6E5")),
                ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#E0B354")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(_p("تنبيه مهم وحدود التقرير", styles["heading"]))
    story.append(disclaimer_box)

    if interpretation.details_ar:
        story.append(
            _section("تفاصيل مبسطة", _bullets(interpretation.details_ar, styles), styles)
        )

    if interpretation.next_steps_ar:
        story.append(
            _section("الخطوات العامة التالية", _bullets(interpretation.next_steps_ar, styles), styles)
        )

    reference_flowables: list = []
    if interpretation.evidence_available and interpretation.evidence.passages:
        reference_flowables.extend(
            _bullets(
                [
                    f"{passage.title or passage.id}"
                    + (f" — {passage.source}" if passage.source else "")
                    for passage in interpretation.evidence.passages
                ],
                styles,
            )
        )
    else:
        reference_flowables.append(
            _p(
                "لم يتوفر أساس معرفي مرجعي مهيأ في هذه البيئة، لذلك اقتصر التفسير على قواعد عامة غير تشخيصية.",
                styles["body"],
            )
        )
    story.append(_section("المراجع المستخدمة", reference_flowables, styles))

    if record.notices:
        story.append(
            _section(
                "ملاحظات وحدود",
                _bullets([notice.message_ar for notice in record.notices], styles),
                styles,
            )
        )

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.6, color=_RULE, spaceAfter=4))
    story.append(_p(settings.report_footer_note, styles["small"]))
    return story


def _format_dt(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
