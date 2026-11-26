"""مخططات نتيجة التحليل والتفسير الصادرين من محرك RAG."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from .common import MEDICAL_DISCLAIMER_AR, Notice


class SignalBand(str, Enum):
    """تصنيف عام لمستوى الإشارة، وليس تصنيفًا مرضيًا."""

    low = "low"
    moderate = "moderate"
    high = "high"
    indeterminate = "indeterminate"


class ModelInfo(BaseModel):
    """بيانات النموذج الذي أنتج نتيجة التحليل."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., description="اسم نموذج التحليل.", examples=["external-analysis-model"])
    version: str = Field(..., description="إصدار النموذج.", examples=["1.4.0"])
    simulated: bool = Field(
        default=False,
        description="true عندما تكون النتيجة من بديل توضيحي وليست من نموذج إنتاجي.",
    )
    inference_ms: float | None = Field(
        default=None, ge=0, description="زمن الاستدلال بالمللي ثانية."
    )


class SignalSummary(BaseModel):
    """ملخص رقمي للنتيجة؛ لا يحمل أي دلالة تشخيصية بحد ذاته."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "score": 0.34,
                "band": "moderate",
                "quality_flags": ["quiet_environment"],
            }
        },
    )

    score: float = Field(
        ..., ge=0, le=1, description="درجة متصلة بين 0 و1 من نموذج التحليل."
    )
    band: SignalBand = Field(..., description="تصنيف عام للدرجة: low/moderate/high/indeterminate.")
    quality_flags: list[str] = Field(
        default_factory=list,
        description="ملاحظات جودة التسجيل أو الإشارة، مثل `low_snr` أو `clipping_detected`.",
    )


class EvidencePassage(BaseModel):
    """مقطع مرجعي مُسترجع من محرك المعرفة (إن توفّر)."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., description="معرّف المقطع في قاعدة المعرفة.")
    title: str | None = Field(default=None, description="عنوان المقطع.")
    source: str | None = Field(default=None, description="اسم المصدر المرجعي.")
    url: str | None = Field(default=None, description="رابط المصدر إن وُجد.")
    snippet: str = Field(..., description="مقتطف نصي قصير من المقطع.")


class EvidenceInfo(BaseModel):
    """حالة الاسترجاع: متاح أو غير مهيأ، مع المقاطع المسترجعة."""

    model_config = ConfigDict(extra="forbid")

    available: bool = Field(
        ..., description="false عندما لا يكون محرك المعرفة مهيأ أو لا يعيد أي مقطع."
    )
    retriever: str = Field(
        ..., description="اسم محرك الاسترجاع المستخدم.", examples=["unconfigured"]
    )
    passages: list[EvidencePassage] = Field(
        default_factory=list, description="المقاطع المسترجعة، وقد تكون فارغة."
    )


class Interpretation(BaseModel):
    """التفسير العربي المبسّط الخارج من محرك RAG."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "summary_ar": (
                    "تشير المؤشرات الصوتية إلى نمط قد يستحق المتابعة دون داعٍ للقلق، "
                    "مع أهمية أخذ جودة التسجيل في الحسبان."
                ),
                "details_ar": [
                    "تردد الصوت الأساسي وثباته يقعان في نطاق واسع وشائع.",
                    "نسبة التوافقي إلى الضجيج تُظهر صوتًا واضحًا نسبيًا.",
                ],
                "next_steps_ar": [
                    "أعد تسجيل العينة في مكان هادئ لمقارنة النتائج.",
                    "إذا استمرت شكوى صوتية أكثر من أسبوعين فراجع طبيب أنف وأذن وحنجرة.",
                ],
                "evidence": {
                    "available": False,
                    "retriever": "unconfigured",
                    "passages": [],
                },
                "composer": "template",
                "evidence_available": False,
                "is_diagnosis": False,
            }
        },
    )

    summary_ar: str = Field(..., description="ملخص عربي مبسّط ومطمئن بحدود النتيجة.")
    details_ar: list[str] = Field(
        default_factory=list, description="نقاط شرح مبسّطة، كل نقطة بلغة عامة."
    )
    next_steps_ar: list[str] = Field(
        default_factory=list, description="خطوات عامة تالية، دون تعليمات علاجية."
    )
    evidence: EvidenceInfo
    composer: str = Field(
        default="template",
        description="الطريقة المستخدمة في الصياغة: `template` أو `llm`.",
    )
    evidence_available: bool = Field(
        default=False, description="هل استند التفسير إلى مقاطع مرجعية مُسترجعة."
    )
    disclaimer_ar: str = Field(
        default=MEDICAL_DISCLAIMER_AR, description="إخلاء مسؤولية طبي ثابت."
    )
    is_diagnosis: bool = Field(
        default=False, description="دائمًا false؛ التفسير ليس تشخيصًا."
    )


class AnalyzeFeaturesResponse(BaseModel):
    """استجابة تحليل كاملة: نتيجة النموذج + التفسير + التنبيهات."""

    model_config = ConfigDict(extra="forbid")

    analysis_id: str = Field(..., description="معرّف التحليل، يُستخدم لطلب تقرير PDF.")
    created_at: datetime = Field(..., description="وقت إنشاء التحليل (UTC).")
    model: ModelInfo
    signal: SignalSummary
    interpretation: Interpretation
    notices: list[Notice] = Field(
        default_factory=list, description="تنبيهات توضح حدود النتيجة أو تكاملات غير مهيأة."
    )
    is_medical_diagnosis: bool = Field(
        default=False, description="دائمًا false."
    )
    medical_disclaimer_ar: str = Field(
        default=MEDICAL_DISCLAIMER_AR, description="نص إخلاء المسؤولية الطبي."
    )
