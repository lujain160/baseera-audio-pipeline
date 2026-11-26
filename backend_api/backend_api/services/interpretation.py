"""محرك التفسير: استرجاع مرجعي (R) ثم صياغة عربية مبسّطة (G).

قواعد الصياغة الملتزمة بها:
* لا تشخيص، ولا ترجيح لمرض، ولا تطمين مطلق («لا يوجد ما يقلق نهائيًا»).
* لغة عربية بسيطة ومطمئنة، مع بيان حدود النتيجة والخطوة العامة التالية.
* عند غياب قاعدة المعرفة يُعلَن ذلك صراحةً في النص وفي التنبيهات.
* التوليد قابل للاستبدال: ``TemplateComposer`` افتراضيًا، و``LlmComposer``
  عند ضبط ``INTERPRETATION_LLM_URL``، مع رجوع آمن إلى القالب عند أي فشل.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

import httpx

from ..config import Settings
from ..schemas import (
    MEDICAL_DISCLAIMER_AR,
    EvidenceInfo,
    EvidencePassage,
    Interpretation,
    Notice,
    Severity,
    SignalBand,
)
from ..schemas.features import VocalFeatures
from .analyzer import ModelPrediction
from .retriever import RetrievalOutcome, RetrievalQuery, Retriever, RetrievedPassage

logger = logging.getLogger(__name__)

_SAFE_OUTPUT_BLOCKLIST = (
    "أنت مصاب",
    "لديك مرض",
    "تشخيص مؤكد",
    "نؤكد إصابتك",
    "تأكد إصابتك",
    "you have",
    "you are diagnosed",
)


@dataclass(frozen=True, slots=True)
class SignalContext:
    """ملخص رقمي غير شخصي يُستخدم للاسترجاع والصياغة."""

    band: SignalBand
    score: float
    quality_flags: tuple[str, ...]
    duration_sec: float
    f0_mean_hz: float | None = None
    jitter_local_pct: float | None = None
    shimmer_local_pct: float | None = None
    hnr_db: float | None = None
    pause_ratio: float | None = None
    speech_rate_syllables_per_sec: float | None = None
    core_fields: tuple[str, ...] = ()
    simulated: bool = False

    @classmethod
    def from_inputs(cls, features: VocalFeatures, prediction: ModelPrediction) -> "SignalContext":
        return cls(
            band=prediction.band,
            score=prediction.score,
            quality_flags=prediction.quality_flags,
            duration_sec=features.duration_sec,
            f0_mean_hz=features.f0_mean_hz,
            jitter_local_pct=features.jitter_local_pct,
            shimmer_local_pct=features.shimmer_local_pct,
            hnr_db=features.hnr_db,
            pause_ratio=features.pause_ratio,
            speech_rate_syllables_per_sec=features.speech_rate_syllables_per_sec,
            core_fields=tuple(features.provided_core_fields()),
            simulated=prediction.simulated,
        )


@dataclass(frozen=True, slots=True)
class ComposedText:
    summary_ar: str
    details_ar: list[str]
    next_steps_ar: list[str]
    composer: str
    notices: tuple[Notice, ...] = field(default_factory=tuple)


class TemplateComposer:
    """صياغة حتمية غير تشخيصية؛ تعمل دون أي نموذج لغوي خارجي."""

    name = "template"

    async def compose(
        self, context: SignalContext, passages: tuple[RetrievedPassage, ...]
    ) -> ComposedText:
        summary = {
            SignalBand.low: (
                "المؤشرات الصوتية في هذه العينة تقع في نمط لا يستدعي القلق. "
                "قد تختلف هذه المؤشرات من تسجيل لآخر بحسب الميكروفون وطريقة التسجيل، "
                "وهذه القراءة لا تعني وجود مرض ولا تنفي وجوده."
            ),
            SignalBand.moderate: (
                "تشير المؤشرات الصوتية إلى بعض التغيّرات التي قد تستحق المتابعة، "
                "ولا يعني ذلك وجود مشكلة صحية. قد تفسّرها عوامل مؤقتة مثل الإجهاد الصوتي "
                "أو جفاف الحلق أو ضجيج المكان أثناء التسجيل."
            ),
            SignalBand.high: (
                "تشير المؤشرات الصوتية إلى تغيّر يستحق الانتباه والمتابعة مع مختص مؤهل. "
                "هذا ليس تشخيصًا، فالتسجيل الواحد قد يتأثر بجودة الميكروفون والضجيج المحيط، "
                "والمتابعة المهنية هي الطريقة الصحيحة للتحقق."
            ),
            SignalBand.indeterminate: (
                "لا تكفي المؤشرات المتاحة حاليًا لتكوين ملاحظة واضحة عن الصوت. "
                "غالبًا ما يعالج ذلك بإعادة التسجيل في بيئة هادئة وبعينة أطول."
            ),
        }[context.band]

        details: list[str] = [
            "النتيجة مبنية على خصائص صوتية رقمية استُخرجت مسبقًا، ولم يُحلَّل ملف صوتي خام في هذه الخدمة."
        ]

        if context.f0_mean_hz is not None:
            details.append(
                f"متوسط تردد الصوت الأساسي في العينة نحو {context.f0_mean_hz:.0f} هرتز، "
                "وهو يصف طبقة الصوت ولا يحدد حالة صحية."
            )
        if context.jitter_local_pct is not None:
            details.append(
                f"مؤشر ثبات التردد (jitter) نحو {context.jitter_local_pct:.2f}%، "
                "ويُقرأ دائمًا مع جودة التسجيل لا بمعزل عنه."
            )
        if context.shimmer_local_pct is not None:
            details.append(
                f"مؤشر ثبات السعة (shimmer) نحو {context.shimmer_local_pct:.2f}%، "
                "وقد يتأثر بمستوى الصوت والبعد عن الميكروفون."
            )
        if context.hnr_db is not None:
            details.append(
                f"نسبة التوافقي إلى الضجيج نحو {context.hnr_db:.1f} ديسيبل، "
                "وهي حساسة لضجيج المكان ومستوى التسجيل."
            )
        if context.pause_ratio is not None:
            details.append(
                f"نسبة الصمت في العينة نحو {context.pause_ratio * 100:.0f}%، "
                "وتتغير بطبيعة الكلام والوقفات الاختيارية."
            )

        degraded_quality = any(
            flag in {"low_snr", "clipping_detected", "noisy_environment"}
            for flag in context.quality_flags
        )
        if degraded_quality:
            summary += (
                " ملاحظة: جودة التسجيل في هذه العينة محدودة، لذلك قد لا تعكس القراءة "
                "أداء الصوت بدقة، ويُفضَّل إعادة التسجيل قبل الأخذ بالنتيجة."
            )

        details.extend(_quality_flag_details(context.quality_flags))

        if passages:
            details.append(
                f"استُند في الصياغة إلى {len(passages)} مقطعًا مرجعيًا من قاعدة المعرفة المهيأة، "
                "وهي مدرجة في قسم المراجع."
            )
        else:
            details.append(
                "لم يتوفر أساس معرفي مرجعي مهيأ في هذه البيئة، لذلك اقتصر التفسير على قواعد صياغة عامة غير تشخيصية."
            )

        details.append(
            "هذه قراءة احتمالية غير حاسمة، ولا تستبعد وجود حالة صحية ولا تثبتها."
        )

        next_steps: list[str] = [
            "أعد تسجيل عينة جديدة في مكان هادئ مع تثبيت المسافة عن الميكروفون للحصول على مقارنة أدق."
        ]
        if context.band in {SignalBand.moderate, SignalBand.high}:
            next_steps.append(
                "إذا كانت لديك شكوى صوتية مستمرة (بحة، تعب عند الكلام، تغيّر في طبقة الصوت، أو ألم) "
                "لأكثر من أسبوعين، فراجع طبيب أنف وأذن وحنجرة أو أخصائي تخاطب لتقييم مباشر."
            )
        else:
            next_steps.append(
                "إذا ظهرت لاحقًا شكوى صوتية مستمرة أو ازدادت، فراجع مختصًا لتقييمها."
            )
        next_steps.extend(
            [
                "احتفظ بهذا الملخص وشاركه مع المختص إن قررت المراجعة.",
                "لا تستخدم هذه النتيجة لتغيير أي دواء أو خطة علاج موصوفة.",
            ]
        )

        if context.simulated:
            details.insert(
                0,
                "تنبيه: هذه النتيجة ناتجة عن بديل توضيحي (simulated) وليست من نموذج تحليل إنتاجي.",
            )

        notices: list[Notice] = []
        if context.simulated:
            notices.append(
                Notice(
                    code="simulated_analysis",
                    message_ar=(
                        "النتيجة صادرة عن بديل توضيحي مُفعَّل للتطوير، ولا تمثل تحليلًا سريريًا."
                    ),
                    severity=Severity.warning,
                )
            )
        return ComposedText(
            summary_ar=summary,
            details_ar=details,
            next_steps_ar=next_steps,
            composer=self.name,
            notices=tuple(notices),
        )


class LlmComposer:
    """توليد الصياغة عبر خدمة لغوية خارجية اختيارية.

    العقد المتوقع من الخدمة::

        POST {INTERPRETATION_LLM_URL}
        {"system": "...", "user": "...", "max_tokens": 700, "language": "ar"}
        -> 200 {"text": "{\"summary_ar\": ..., \"details_ar\": [...], \"next_steps_ar\": [...]}"}
        (يُقبل أيضًا شكل OpenAI: {"choices":[{"message":{"content": "..."}}]})

    عند أي فشل أو خرج غير مطابق للقيود يُرجع القالب الآمن مع تنبيه.
    """

    name = "llm"

    def __init__(self, settings: Settings, fallback: TemplateComposer | None = None) -> None:
        if not settings.interpretation_llm_url:
            raise ValueError("INTERPRETATION_LLM_URL is not configured")
        self._url = settings.interpretation_llm_url
        self._timeout = settings.interpretation_llm_timeout_sec
        self._fallback = fallback or TemplateComposer()

    async def compose(
        self, context: SignalContext, passages: tuple[RetrievedPassage, ...]
    ) -> ComposedText:
        system_prompt = (
            "أنت محرر نصوص صحية عامة. المطلوب: صياغة عربية بسيطة ومطمئنة لملخص تحليل صوتي. "
            "ممنوع تمامًا: أي تشخيص، أو ترجيح لمرض، أو ضمانات صحية، أو وصف دواء أو علاج. "
            "اذكر حدود النتيجة والخطوة العامة التالية. أعد JSON فقط بالحقول: "
            "summary_ar (نص)، details_ar (قائمة نصوص)، next_steps_ar (قائمة نصوص)."
        )
        references = "\n".join(
            f"- ({passage.source or passage.id}) {passage.text}" for passage in passages
        ) or "لا توجد مراجع متاحة؛ لا تخترع مراجع ولا تستشهد بغير المذكور."
        user_prompt = (
            f"التصنيف العام: {context.band.value}\n"
            f"الدرجة: {context.score:.3f}\n"
            f"ملاحظات الجودة: {', '.join(context.quality_flags) or 'لا يوجد'}\n"
            f"المراجع المتاحة:\n{references}"
        )

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    self._url,
                    json={
                        "system": system_prompt,
                        "user": user_prompt,
                        "max_tokens": 700,
                        "language": "ar",
                    },
                )
            response.raise_for_status()
            text = _extract_llm_text(response.json())
            parsed = _parse_composition(text)
        except Exception as exc:  # noqa: BLE001 - أي فشل يعود إلى صياغة آمنة
            logger.warning("llm_composer_failed type=%s", type(exc).__name__)
            fallback = await self._fallback.compose(context, passages)
            return ComposedText(
                summary_ar=fallback.summary_ar,
                details_ar=fallback.details_ar,
                next_steps_ar=fallback.next_steps_ar,
                composer=self._fallback.name,
                notices=fallback.notices
                + (
                    Notice(
                        code="llm_composer_fallback",
                        message_ar="تعذّر استخدام الصياغة اللغوية الخارجية، فاستُخدمت صياغة القالب الآمنة.",
                        severity=Severity.info,
                    ),
                ),
            )

        return ComposedText(
            summary_ar=parsed["summary_ar"],
            details_ar=parsed["details_ar"],
            next_steps_ar=parsed["next_steps_ar"],
            composer=self.name,
        )


def _extract_llm_text(body: object) -> str:
    if isinstance(body, dict):
        if isinstance(body.get("text"), str):
            return body["text"]
        choices = body.get("choices")
        if isinstance(choices, list) and choices:
            message = choices[0].get("message") if isinstance(choices[0], dict) else None
            if isinstance(message, dict) and isinstance(message.get("content"), str):
                return message["content"]
    raise ValueError("unsupported LLM response shape")


def _parse_composition(raw: str) -> dict:
    import json

    cleaned = raw.strip()
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, re.DOTALL)
    if fenced:
        cleaned = fenced.group(1)
    data = json.loads(cleaned)
    summary = str(data.get("summary_ar") or "").strip()
    details = [str(item).strip() for item in data.get("details_ar") or [] if str(item).strip()]
    next_steps = [
        str(item).strip() for item in data.get("next_steps_ar") or [] if str(item).strip()
    ]
    if not summary or not next_steps:
        raise ValueError("incomplete composition")
    combined = " ".join([summary, *details, *next_steps]).lower()
    if any(term.lower() in combined for term in _SAFE_OUTPUT_BLOCKLIST):
        raise ValueError("unsafe composition rejected")
    return {"summary_ar": summary, "details_ar": details[:8], "next_steps_ar": next_steps[:6]}


@dataclass(frozen=True, slots=True)
class InterpretationResult:
    interpretation: Interpretation
    notices: tuple[Notice, ...] = field(default_factory=tuple)


class InterpretationEngine:
    """يجمع الاسترجاع والصياغة في خطوة واحدة قابلة للاستبدال والاختبار."""

    def __init__(self, retriever: Retriever, composer=None) -> None:
        self._retriever = retriever
        self._composer = composer or TemplateComposer()

    async def interpret(self, context: SignalContext) -> InterpretationResult:
        query = RetrievalQuery(
            band=context.band.value,
            score=context.score,
            quality_flags=context.quality_flags,
            core_fields=context.core_fields,
        )
        outcome: RetrievalOutcome = await self._retriever.retrieve(query)
        composed = await self._composer.compose(context, outcome.passages)

        notices = list(composed.notices)
        if not outcome.available:
            notices.append(
                Notice(
                    code=outcome.reason_code or "rag_not_configured",
                    message_ar=(
                        "محرك المعرفة المرجعي غير مهيأ أو لم يُعِد مقاطع مطابقة، "
                        "لذلك صيغ التفسير بقواعد عامة غير تشخيصية دون مراجع."
                    ),
                    severity=Severity.info,
                )
            )
        notices.extend(
            Notice(
                code=f"quality_flag_{flag}",
                message_ar=_quality_flag_message(flag),
                severity=Severity.info,
            )
            for flag in context.quality_flags
            if _quality_flag_message(flag)
        )

        interpretation = Interpretation(
            summary_ar=composed.summary_ar,
            details_ar=composed.details_ar,
            next_steps_ar=composed.next_steps_ar,
            evidence=_to_evidence(outcome),
            composer=composed.composer,
            evidence_available=outcome.has_passages,
            disclaimer_ar=MEDICAL_DISCLAIMER_AR,
            is_diagnosis=False,
        )
        return InterpretationResult(interpretation=interpretation, notices=tuple(notices))


def _to_evidence(outcome: RetrievalOutcome) -> EvidenceInfo:
    return EvidenceInfo(
        available=outcome.available,
        retriever=outcome.retriever,
        passages=[
            EvidencePassage(
                id=passage.id,
                title=passage.title,
                source=passage.source,
                url=passage.url,
                snippet=_truncate(passage.text, 240),
            )
            for passage in outcome.passages
        ],
    )


def _truncate(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


_QUALITY_MESSAGES = {
    "low_snr": "نسبة الإشارة إلى الضجيج منخفضة؛ قد تقلل دقة المؤشرات الصوتية.",
    "clipping_detected": "يظهر تشبع (clipping) في التسجيل؛ قد يغيّر قيم المؤشرات.",
    "short_recording": "مدة العينة قصيرة؛ يُفضَّل تسجيل أطول لثبات القياس.",
    "noisy_environment": "البيئة كانت غير هادئة أثناء التسجيل؛ قد يؤثر ذلك على القراءة.",
    "quiet_environment": "تم التسجيل في بيئة هادئة، وهذا يدعم موثوقية القراءة.",
}


def _quality_flag_message(flag: str) -> str | None:
    return _QUALITY_MESSAGES.get(flag)


def _quality_flag_details(flags: tuple[str, ...]) -> list[str]:
    return [
        _QUALITY_MESSAGES[flag]
        for flag in flags
        if flag in _QUALITY_MESSAGES and flag != "quiet_environment"
    ]


def build_interpretation_engine(settings: Settings, retriever: Retriever) -> InterpretationEngine:
    """يبني المحرك؛ يستخدم الصياغة اللغوية فقط إذا كانت مهيأة صراحةً."""
    composer = TemplateComposer()
    if settings.interpretation_llm_url:
        logger.info("interpretation_composer=llm")
        composer = LlmComposer(settings, fallback=composer)  # type: ignore[assignment]
    return InterpretationEngine(retriever=retriever, composer=composer)
