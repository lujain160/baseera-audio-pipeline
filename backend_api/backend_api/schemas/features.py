"""مخططات الخصائص الصوتية المستخرجة مسبقًا.

نقطة الاتصال تستقبل **خصائص مستخرجة** فقط؛ لا تُقبل ملفات صوتية خام هنا.
كل الحقول اختيارية باستثناء المدة، مع تحقق من النطاقات واتساق القيم.
"""

from __future__ import annotations

import math
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# الحقول الصوتية الجوهرية التي يُشترط توفر حد أدنى منها.
CORE_ACOUSTIC_FIELDS = (
    "f0_mean_hz",
    "jitter_local_pct",
    "shimmer_local_pct",
    "hnr_db",
    "pause_ratio",
    "speech_rate_syllables_per_sec",
)
MIN_CORE_FIELDS = 3

FiniteFloat = Annotated[float, Field(allow_inf_nan=False)]


class RecordingQuality(BaseModel):
    """مؤشرات جودة التسجيل التي تؤثر على موثوقية التحليل."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "snr_db": 22.5,
                "clipping_ratio": 0.004,
                "noise_floor_dbfs": -58.0,
                "sample_rate_hz": 48000,
                "is_environment_quiet": True,
            }
        },
    )

    snr_db: FiniteFloat | None = Field(
        default=None, ge=-20, le=80, description="نسبة الإشارة إلى الضجيج بالديسيبل."
    )
    clipping_ratio: FiniteFloat | None = Field(
        default=None, ge=0, le=1, description="نسبة العينات المشبعة (0 إلى 1)."
    )
    noise_floor_dbfs: FiniteFloat | None = Field(
        default=None, ge=-120, le=0, description="مستوى أرضية الضجيج بالديسيبل الكامل."
    )
    sample_rate_hz: int | None = Field(
        default=None, ge=8000, le=96000, description="معدل العينات بالهرتز."
    )
    is_environment_quiet: bool | None = Field(
        default=None, description="تأكيد من التطبيق بأن بيئة التسجيل كانت هادئة."
    )


class VocalFeatures(BaseModel):
    """الخصائص الصوتية المستخرجة من تسجيل واحد."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "duration_sec": 6.4,
                "f0_mean_hz": 142.3,
                "f0_std_hz": 18.7,
                "f0_min_hz": 96.0,
                "f0_max_hz": 205.4,
                "jitter_local_pct": 1.12,
                "shimmer_local_pct": 3.45,
                "hnr_db": 21.8,
                "voiced_fraction": 0.68,
                "pause_ratio": 0.22,
                "speech_rate_syllables_per_sec": 4.3,
                "recording_quality": {
                    "snr_db": 24.0,
                    "clipping_ratio": 0.002,
                    "noise_floor_dbfs": -56.0,
                    "sample_rate_hz": 48000,
                    "is_environment_quiet": True,
                },
            }
        },
    )

    duration_sec: FiniteFloat = Field(
        ...,
        gt=0,
        le=300,
        description="مدة التسجيل بالثواني (بحد أقصى 300).",
        examples=[6.4],
    )
    context_tag: Literal["normal", "after_exercise", "temporary_cold"] | None = Field(
        default=None,
        description="سياق التسجيل الذي اختاره المستخدم؛ لا يُعد تشخيصًا أو نتيجة تحليل.",
    )
    user_id: str | None = Field(
        default=None,
        min_length=8,
        max_length=64,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{7,63}$",
        description="معرّف مبهم اختياري؛ يُمنع استخدام اسم أو بريد أو رقم هوية.",
    )
    audio_deleted_locally: bool | None = Field(
        default=None,
        description="إقرار من العميل بحذف التسجيل محليًا؛ لا يستطيع الخادم التحقق منه.",
    )
    f0_mean_hz: FiniteFloat | None = Field(
        default=None, ge=40, le=800, description="متوسط التردد الأساسي (F0) بالهرتز."
    )
    f0_std_hz: FiniteFloat | None = Field(
        default=None, ge=0, le=200, description="الانحراف المعياري للتردد الأساسي."
    )
    f0_min_hz: FiniteFloat | None = Field(
        default=None, ge=30, le=800, description="أدنى تردد أساسي مُقاس."
    )
    f0_max_hz: FiniteFloat | None = Field(
        default=None, ge=30, le=1200, description="أعلى تردد أساسي مُقاس."
    )
    jitter_local_pct: FiniteFloat | None = Field(
        default=None, ge=0, le=20, description="اهتزاز التردد المحلي كنسبة مئوية."
    )
    shimmer_local_pct: FiniteFloat | None = Field(
        default=None, ge=0, le=50, description="اهتزاز السعة المحلي كنسبة مئوية."
    )
    hnr_db: FiniteFloat | None = Field(
        default=None, ge=-30, le=60, description="نسبة التوافقي إلى الضجيج بالديسيبل."
    )
    voiced_fraction: FiniteFloat | None = Field(
        default=None, ge=0, le=1, description="نسبة الإطار الصوتي الجهوري (0 إلى 1)."
    )
    pause_ratio: FiniteFloat | None = Field(
        default=None, ge=0, le=1, description="نسبة زمن الصمت (0 إلى 1)."
    )
    speech_rate_syllables_per_sec: FiniteFloat | None = Field(
        default=None, ge=0, le=12, description="معدل الكلام بمقاطع في الثانية."
    )
    mfcc_mean: list[FiniteFloat] | None = Field(
        default=None,
        min_length=1,
        max_length=512,
        description="متوسط معاملات MFCC (حتى 512 قيمة) إن وُجدت.",
    )
    recording_quality: RecordingQuality | None = Field(
        default=None, description="مؤشرات جودة التسجيل."
    )

    @model_validator(mode="after")
    def _check_consistency(self) -> "VocalFeatures":
        provided_core = [
            name for name in CORE_ACOUSTIC_FIELDS if getattr(self, name) is not None
        ]
        if len(provided_core) < MIN_CORE_FIELDS:
            raise ValueError(
                "الخصائص غير كافية للتحليل: يلزم توفير ثلاث خصائص صوتية على الأقل من "
                f"{', '.join(CORE_ACOUSTIC_FIELDS)}."
            )

        if self.f0_min_hz is not None and self.f0_max_hz is not None:
            if self.f0_max_hz < self.f0_min_hz:
                raise ValueError("f0_max_hz يجب أن يكون أكبر من أو يساوي f0_min_hz.")

        if self.f0_mean_hz is not None:
            if self.f0_min_hz is not None and self.f0_mean_hz < self.f0_min_hz:
                raise ValueError("f0_mean_hz يجب أن يقع بين f0_min_hz وf0_max_hz.")
            if self.f0_max_hz is not None and self.f0_mean_hz > self.f0_max_hz:
                raise ValueError("f0_mean_hz يجب أن يقع بين f0_min_hz وf0_max_hz.")

        perturbation_given = (
            self.jitter_local_pct is not None or self.shimmer_local_pct is not None
        )
        if perturbation_given and self.duration_sec < 2.0:
            raise ValueError(
                "مدة التسجيل قصيرة جدًا لحساب مؤشرات الاهتزاز؛ يلزم ثانيتان على الأقل."
            )

        values = [
            value
            for value in self.model_dump(exclude_none=True).values()
            if isinstance(value, float)
        ]
        if any(math.isnan(value) or math.isinf(value) for value in values):
            raise ValueError("القيم الرقمية يجب أن تكون أعدادًا حقيقية منتهية.")

        return self

    def provided_core_fields(self) -> list[str]:
        """أسماء الخصائص الجوهرية المتوفرة (تُسجَّل كعدد فقط، لا كقيم)."""
        return [name for name in CORE_ACOUSTIC_FIELDS if getattr(self, name) is not None]
