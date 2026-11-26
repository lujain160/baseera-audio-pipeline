"""نقطة الاتصال: GET /health

تُظهر جاهزية الخدمة وحالة التكاملات (نموذج التحليل، محرك المعرفة، مخزن خط الأساس)
دون كشف أي قيمة سرية أو بيانات مستخدمين.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from ..config import Settings
from ..services.arabic_text import SHAPING_AVAILABLE
from .deps import get_app_settings, get_container

router = APIRouter(tags=["Health"])


class IntegrationStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    configured: bool = Field(..., description="هل التكامل مهيأ في هذه البيئة؟")
    detail: str = Field(..., description="وصف موجز لحالة التهيئة دون أي أسرار.")


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str = Field(..., description="`ok` أو `degraded`.")
    version: str
    environment: str
    analysis_model: IntegrationStatus
    retrieval_engine: IntegrationStatus
    interpretation_llm: IntegrationStatus
    baseline_store: IntegrationStatus
    report_pdf: IntegrationStatus
    disclaimer_ar: str


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="حالة الخدمة والتكاملات",
    description=(
        "يعيد حالة الخدمة وحالة التكاملات المطلوبة للتشغيل:\n\n"
        "* `analysis_model.configured=false` يعني أن `POST /analyze-features` سيعيد `503`.\n"
        "* `retrieval_engine.configured=false` يعني أن التفسير سيعمل بقواعد عامة "
        "وسيظهر تنبيه `rag_not_configured`.\n"
        "* لا تُعاد أي قيم سرية أو بيانات مستخدمين."
    ),
)
async def health(
    settings: Annotated[Settings, Depends(get_app_settings)],
    container: Annotated[object, Depends(get_container)],
) -> HealthResponse:
    analysis_configured = settings.analysis_model_configured
    if settings.enable_demo_analyzer:
        analysis_detail = "بديل توضيحي مُفعَّل (simulated) — ليس نموذجًا إنتاجيًا."
    elif analysis_configured:
        analysis_detail = "خدمة نموذج خارجية مهيأة عبر ANALYSIS_MODEL_URL."
    else:
        analysis_detail = "غير مهيأ: لا نموذج تحليل مربوط، ومسار التحليل يعيد 503."

    if settings.retrieval_configured:
        retrieval_detail = "ملف معرفة مهيأ عبر RETRIEVAL_KB_PATH."
    else:
        retrieval_detail = "غير مهيأ: لا قاعدة معرفة مربوطة، والتفسير يعمل بقواعد عامة."

    healthy = analysis_configured
    return HealthResponse(
        status="ok" if healthy else "degraded",
        version=settings.app_version,
        environment=settings.environment,
        analysis_model=IntegrationStatus(
            configured=analysis_configured, detail=analysis_detail
        ),
        retrieval_engine=IntegrationStatus(
            configured=settings.retrieval_configured,
            detail=retrieval_detail,
        ),
        interpretation_llm=IntegrationStatus(
            configured=settings.interpretation_llm_configured,
            detail=(
                "خدمة صياغة خارجية مهيأة عبر INTERPRETATION_LLM_URL."
                if settings.interpretation_llm_configured
                else "غير مهيأ: تُستخدم صياغة القالب المحلي الآمنة."
            ),
        ),
        baseline_store=IntegrationStatus(
            configured=True,
            detail=(
                "تخزين في ملف JSONL عبر BASELINE_STORE_PATH."
                if settings.baseline_persistent
                else "تخزين مؤقت داخل العملية (يُفقد عند إعادة التشغيل)."
            ),
        ),
        report_pdf=IntegrationStatus(
            configured=SHAPING_AVAILABLE,
            detail=(
                "توليد PDF مع تشكيل عربي فعّال."
                if SHAPING_AVAILABLE
                else "توليد PDF يعمل بجودة عربية منخفضة: مكتبات التشكيل غير مثبّتة."
            ),
        ),
        disclaimer_ar="الخدمة لا تقدّم تشخيصًا طبيًا ولا تُغني عن تقييم مختص مؤهل.",
    )
