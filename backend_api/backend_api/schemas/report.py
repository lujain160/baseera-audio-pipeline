"""مخططات إنشاء تقرير PDF من نتيجة تحليل متاحة."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .analysis import AnalyzeFeaturesResponse


class ReportRequest(BaseModel):
    """يُقبل أحد المصدرين: معرّف تحليل محفوظ، أو كائن تحليل كامل مضمّن."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {"analysis_id": "8f3c1b2e9a7d4c6fb1a2c3d4e5f60718"},
                {
                    "analysis": {
                        "analysis_id": "8f3c1b2e9a7d4c6fb1a2c3d4e5f60718",
                        "created_at": "2026-11-24T10:12:00Z",
                        "model": {
                            "name": "external-analysis-model",
                            "version": "1.4.0",
                            "simulated": False,
                            "inference_ms": 42.5,
                        },
                        "signal": {
                            "score": 0.34,
                            "band": "moderate",
                            "quality_flags": ["quiet_environment"],
                        },
                        "interpretation": {
                            "summary_ar": "تشير المؤشرات الصوتية إلى نمط قد يستحق المتابعة دون داعٍ للقلق.",
                            "details_ar": ["تردد الصوت الأساسي يقع في نطاق شائع."],
                            "next_steps_ar": ["أعد التسجيل في مكان هادئ للمقارنة."],
                            "evidence": {
                                "available": False,
                                "retriever": "unconfigured",
                                "passages": [],
                            },
                            "composer": "template",
                            "evidence_available": False,
                            "is_diagnosis": False,
                        },
                        "notices": [],
                        "is_medical_diagnosis": False,
                    }
                },
            ]
        },
    )

    analysis_id: str | None = Field(
        default=None,
        min_length=8,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
        description="معرّف تحليل سابق أنتجته `POST /analyze-features`.",
    )
    analysis: AnalyzeFeaturesResponse | None = Field(
        default=None,
        description="كائن التحليل كاملًا، بديل عن `analysis_id` عند عدم وجود تخزين.",
    )
    report_locale: str = Field(
        default="ar",
        pattern=r"^(ar|ar-YE|ar-SA)$",
        description="لغة التقرير؛ العربية هي المدعومة حاليًا.",
    )

    @model_validator(mode="after")
    def _exactly_one_source(self) -> "ReportRequest":
        if bool(self.analysis_id) == bool(self.analysis):
            raise ValueError(
                "يجب تقديم أحد المصدرين فقط: `analysis_id` أو `analysis` (وليست الاثنين معًا)."
            )
        return self
