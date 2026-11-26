"""مخططات نقطة الاتصال الخاصة بخط الأساس (Baseline)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from .features import VocalFeatures

# معرّف مبهم فقط؛ يُرفض أي نص يشبه الاسم أو البريد الإلكتروني.
SUBJECT_KEY_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]{7,63}$"


class BaselineRequest(BaseModel):
    """بيانات خط الأساس التي تُرسل من التطبيق بعد تسجيل مرجعي."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "subject_key": "subject_7f3a9c21",
                "captured_at": "2026-11-20T09:15:00Z",
                "session_ref": "session_20261120_a",
                "features": {
                    "duration_sec": 6.0,
                    "f0_mean_hz": 138.0,
                    "jitter_local_pct": 0.95,
                    "shimmer_local_pct": 3.1,
                    "hnr_db": 23.4,
                    "pause_ratio": 0.19,
                    "speech_rate_syllables_per_sec": 4.1,
                },
            }
        },
    )

    subject_key: str = Field(
        ...,
        pattern=SUBJECT_KEY_PATTERN,
        description=(
            "معرّف مبهم للمستخدم أُنشئ في التطبيق (8 إلى 64 حرفًا من A-Z a-z 0-9 . _ -). "
            "لا تُرسل أسماء أو بريدًا إلكترونيًا أو أرقام هوية."
        ),
        examples=["subject_7f3a9c21"],
    )
    captured_at: datetime | None = Field(
        default=None,
        description="وقت التقاط خط الأساس (UTC). إن غاب يُستخدم وقت الاستلام.",
    )
    session_ref: str | None = Field(
        default=None,
        max_length=64,
        pattern=r"^[A-Za-z0-9._-]+$",
        description="مرجع جلسة التسجيل، اختياري ومعرّف بمبهم.",
    )
    features: VocalFeatures = Field(..., description="خصائص التسجيل المرجعي.")


class BaselineRecord(BaseModel):
    """السجل المحفوظ/المعاد من مخزن خط الأساس."""

    model_config = ConfigDict(extra="forbid")

    record_id: str = Field(..., description="معرّف السجل داخل المخزن.")
    subject_key: str = Field(..., description="نفس المعرّف المبهم المرسل في الطلب.")
    captured_at: datetime = Field(..., description="وقت التقاط خط الأساس.")
    stored_at: datetime = Field(..., description="وقت الحفظ في المخزن.")
    store: str = Field(
        ..., description="نوع المخزن المستخدم: `memory` أو `json_file`.", examples=["memory"]
    )
    features: VocalFeatures = Field(..., description="الخصائص المرجعية كما حُفظت.")


class BaselineResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    baseline: BaselineRecord
    note_ar: str = Field(
        default=(
            "خط الأساس مرجع مقارنة فقط، وليس تقييمًا طبيًا ولا حكمًا على الحالة الصحية."
        ),
        description="توضيح دلالة خط الأساس.",
    )
    is_medical_diagnosis: bool = Field(default=False, description="دائمًا false.")
