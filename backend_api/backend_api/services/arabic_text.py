"""تجهيز النص العربي للعرض في PDF.

PDF لا يتعامل مع العربية بشكل صحيح دون خطوتين: تشكيل الحروف المتصلة
(reshaping) ثم ترتيب ثنائي الاتجاه (bidi). تُستخدم لذلك مكتبتان قياسيتان
(``arabic-reshaper`` و``python-bidi``). عند غيابهما يعمل التقرير لكن بجودة
عرض عربية منخفضة، ويُعلن ذلك في السجلات لا في الاستجابة.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

try:  # pragma: no cover - يعتمد على بيئة التشغيل
    import arabic_reshaper

    try:
        from bidi.algorithm import get_display  # type: ignore
    except ImportError:  # pragma: no cover
        from bidi import get_display  # type: ignore

    SHAPING_AVAILABLE = True
except Exception:  # noqa: BLE001 pragma: no cover
    arabic_reshaper = None  # type: ignore[assignment]
    get_display = None  # type: ignore[assignment]
    SHAPING_AVAILABLE = False
    logger.warning("arabic_shaping_unavailable pdf_arabic_quality=degraded")

_XML_ESCAPES = (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;"))


def escape_markup(text: str) -> str:
    """يهرّب محارف XML الخاصة بـ ReportLab Paragraph."""
    for raw, encoded in _XML_ESCAPES:
        text = text.replace(raw, encoded)
    return text


def shape(text: str) -> str:
    """يعيد نصًا عربيًا مُشكَّلًا ومرتّبًا بصريًا للطباعة (بعد التهريب)."""
    safe = escape_markup(text)
    if not SHAPING_AVAILABLE or not safe:
        return safe
    try:
        return get_display(arabic_reshaper.reshape(safe))  # type: ignore[misc]
    except Exception:  # noqa: BLE001 - لا يُسقط التقرير بسبب نص واحد
        logger.warning("arabic_shaping_failed_for_paragraph")
        return safe
