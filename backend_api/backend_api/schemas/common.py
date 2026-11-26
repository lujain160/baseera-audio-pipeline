"""عناصر الاستجابة المشتركة: أخطاء، تنبيهات، وإخلاء مسؤولية طبي."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

MEDICAL_DISCLAIMER_AR = (
    "هذه النتيجة ملاحظة عامة مبنية على خصائص صوتية رقمية، وليست تشخيصًا طبيًا، "
    "ولا تستبعد وجود أي حالة صحية، ولا تُغني عن تقييم طبيب أو أخصائي مؤهل. "
    "لا تعتمد عليها لاتخاذ قرار علاجي أو للتوقف عن أي علاج موصوف."
)


class Severity(str, Enum):
    info = "info"
    warning = "warning"


class Notice(BaseModel):
    """تنبيه غير معطّل يشرح حدود النتيجة أو حالة تكامل غير مهيأ."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(
        ...,
        description="رمز ثابت للتنبيه، مثل `rag_not_configured` أو `low_recording_quality`.",
        examples=["rag_not_configured"],
    )
    message_ar: str = Field(..., description="شرح عربي مبسّط للمستخدم.")
    severity: Severity = Field(default=Severity.info, description="درجة أهمية التنبيه.")


class ErrorDetail(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str | None = Field(
        default=None, description="مسار الحقل المسبب للخطأ، مثل `duration_sec`."
    )
    type: str | None = Field(default=None, description="نوع الخطأ التقني من طبقة التحقق.")
    message_ar: str = Field(..., description="شرح عربي مبسّط للخطأ.")


class ErrorBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(
        ...,
        description="رمز الخطأ الثابت.",
        examples=["analysis_model_not_configured"],
    )
    message_ar: str = Field(..., description="رسالة عربية واضحة.")
    message_en: str | None = Field(default=None, description="رسالة إنجليزية موجزة.")
    hint_ar: str | None = Field(default=None, description="ما الذي يمكن فعله لمعالجة الحالة.")
    details: list[ErrorDetail] | None = Field(
        default=None, description="تفاصيل على مستوى الحقول عند أخطاء التحقق."
    )
    request_id: str | None = Field(default=None, description="معرّف الطلب لأغراض التتبع.")
    is_medical_diagnosis: bool = Field(
        default=False, description="دائمًا false؛ لا تحمل الاستجابات أي تشخيص طبي."
    )


class ErrorResponse(BaseModel):
    """صيغة موحّدة لكل استجابات الأخطاء."""

    model_config = ConfigDict(extra="forbid")

    error: ErrorBody
