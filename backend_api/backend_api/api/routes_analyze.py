"""نقطة الاتصال: POST /analyze-features

يستقبل الخصائص الصوتية المستخرجة مسبقًا، يتحقق منها، يستدعي نموذج التحليل، ثم
يمرر النتيجة إلى محرك التفسير (RAG) ويعيد ملخصًا عربيًا غير تشخيصي.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, status
from fastapi import Body

from ..errors import AnalysisModelFailedError, AnalysisModelNotConfiguredError
from ..schemas import (
    MEDICAL_DISCLAIMER_AR,
    AnalyzeFeaturesResponse,
    ErrorResponse,
    ModelInfo,
    SignalSummary,
    VocalFeatures,
)
from ..services import AnalysisModel, AnalysisRepository, InterpretationEngine, SignalContext
from .deps import get_analysis_repository, get_analyzer, get_interpreter

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Analysis"])

_FEATURES_EXAMPLES = {
    "typical_adult_sample": {
        "summary": "عينة نموذجية لتسجيل قصير بجودة مقبولة",
        "value": {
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
        },
    },
    "minimal_sample": {
        "summary": "الحد الأدنى المقبول: ثلاث خصائص جوهرية",
        "value": {
            "duration_sec": 3.2,
            "f0_mean_hz": 168.0,
            "jitter_local_pct": 1.4,
            "hnr_db": 19.5,
        },
    },
}

_RESPONSE_EXAMPLE = {
    "analysis_id": "8f3c1b2e9a7d4c6fb1a2c3d4e5f60718",
    "created_at": "2026-11-24T10:12:00Z",
    "model": {
        "name": "external-analysis-model",
        "version": "1.4.0",
        "simulated": False,
        "inference_ms": 42.5,
    },
    "signal": {"score": 0.34, "band": "moderate", "quality_flags": ["quiet_environment"]},
    "interpretation": {
        "summary_ar": (
            "تشير المؤشرات الصوتية إلى بعض التغيّرات التي قد تستحق المتابعة، "
            "ولا يعني ذلك وجود مشكلة صحية."
        ),
        "details_ar": [
            "النتيجة مبنية على خصائص صوتية رقمية استُخرجت مسبقًا.",
            "لم يتوفر أساس معرفي مرجعي مهيأ في هذه البيئة، لذلك اقتصر التفسير على قواعد عامة.",
        ],
        "next_steps_ar": [
            "أعد تسجيل عينة جديدة في مكان هادئ لمقارنة أدق.",
            "إذا استمرت شكوى صوتية أكثر من أسبوعين فراجع طبيب أنف وأذن وحنجرة أو أخصائي تخاطب.",
        ],
        "evidence": {"available": False, "retriever": "unconfigured", "passages": []},
        "composer": "template",
        "evidence_available": False,
        "disclaimer_ar": MEDICAL_DISCLAIMER_AR,
        "is_diagnosis": False,
    },
    "notices": [
        {
            "code": "rag_not_configured",
            "message_ar": "محرك المعرفة المرجعي غير مهيأ، لذلك صيغ التفسير بقواعد عامة.",
            "severity": "info",
        }
    ],
    "is_medical_diagnosis": False,
    "medical_disclaimer_ar": MEDICAL_DISCLAIMER_AR,
}


@router.post(
    "/analyze-features",
    response_model=AnalyzeFeaturesResponse,
    status_code=status.HTTP_200_OK,
    summary="تحليل خصائص صوتية مستخرجة مسبقًا",
    description=(
        "يستقبل **خصائص صوتية مستخرجة مسبقًا** (JSON) ولا يستقبل ملفات صوتية خام.\n\n"
        "الخطوات: التحقق من المدخلات ← استدعاء نموذج التحليل ← تمرير النتيجة إلى محرك "
        "التفسير (RAG) ← إعادة ملخص عربي مبسّط ومطمئن.\n\n"
        "**حدود مهمة**\n"
        "* الاستجابة ليست تشخيصًا طبيًا، و`is_medical_diagnosis` دائمًا `false`.\n"
        "* عند غياب نموذج تحليل مهيأ تُرفض العملية بـ `503` دون أي نتيجة مختلقة.\n"
        "* عند غياب محرك المعرفة تُعاد النتيجة مع تفسير قائم على قواعد عامة وتنبيه "
        "`rag_not_configured`.\n\n"
        "**رموز الحالات**\n"
        "* `200` تحليل مكتمل.\n"
        "* `422` مدخلات غير صالحة (نطاق خارج الحدود، خصائص غير كافية، حقول غير معروفة).\n"
        "* `502` نموذج التحليل مهيأ لكنه فشل أو أعاد استجابة غير صالحة.\n"
        "* `503` نموذج التحليل غير مهيأ في هذه البيئة."
    ),
    response_description="نتيجة تحليل مع تفسير عربي غير تشخيصي وتنبيهات الحدود",
    responses={
        200: {
            "description": "تحليل مكتمل (غير تشخيصي)",
            "content": {"application/json": {"example": _RESPONSE_EXAMPLE}},
        },
        422: {
            "model": ErrorResponse,
            "description": "مدخلات غير صالحة: تفاصيل على مستوى الحقول",
            "content": {
                "application/json": {
                    "example": {
                        "error": {
                            "code": "validation_error",
                            "message_ar": "بيانات الطلب غير صالحة. راجع الحقول المذكورة في التفاصيل.",
                            "message_en": "Request payload failed validation.",
                            "details": [
                                {
                                    "field": "duration_sec",
                                    "type": "greater_than",
                                    "message_ar": "القيمة يجب أن تكون أكبر من 0.",
                                }
                            ],
                            "is_medical_diagnosis": False,
                        }
                    }
                }
            },
        },
        502: {
            "model": ErrorResponse,
            "description": "فشل نموذج التحليل",
            "content": {
                "application/json": {
                    "example": {
                        "error": {
                            "code": "analysis_model_failed",
                            "message_ar": "تعذّر الحصول على نتيجة من نموذج التحليل.",
                            "message_en": "The analysis model failed to return a result.",
                            "hint_ar": "أعد المحاولة لاحقًا، وتحقّق من توفر خدمة النموذج.",
                            "is_medical_diagnosis": False,
                        }
                    }
                }
            },
        },
        503: {
            "model": ErrorResponse,
            "description": "نموذج التحليل غير مهيأ",
            "content": {
                "application/json": {
                    "example": {
                        "error": {
                            "code": "analysis_model_not_configured",
                            "message_ar": "نموذج التحليل غير مهيأ في هذه البيئة، لذلك لم يُنفَّذ أي تحليل.",
                            "message_en": "Analysis model is not configured; no analysis was performed.",
                            "hint_ar": "اضبط ANALYSIS_MODEL_URL أو فعّل ENABLE_DEMO_ANALYZER.",
                            "is_medical_diagnosis": False,
                        }
                    }
                }
            },
        },
    },
)
async def analyze_features(
    features: Annotated[
        VocalFeatures,
        Body(
            description="الخصائص الصوتية المستخرجة مسبقًا من التطبيق.",
            openapi_examples=_FEATURES_EXAMPLES,
        ),
    ],
    analyzer: Annotated[AnalysisModel, Depends(get_analyzer)],
    interpreter: Annotated[InterpretationEngine, Depends(get_interpreter)],
    repository: Annotated[AnalysisRepository, Depends(get_analysis_repository)],
) -> AnalyzeFeaturesResponse:
    """ينفّذ المسار: تحقق ← نموذج ← تفسير ← استجابة موثّقة الحدود."""
    logger.info("analyze_requested core_fields=%s", len(features.provided_core_fields()))

    try:
        prediction = await analyzer.analyze(features)
    except (AnalysisModelNotConfiguredError, AnalysisModelFailedError):
        raise
    except Exception as exc:  # noqa: BLE001 - لا تُكشف التفاصيل الداخلية للعميل
        logger.exception("analysis_model_unexpected_error")
        raise AnalysisModelFailedError() from exc

    context = SignalContext.from_inputs(features, prediction)
    result = await interpreter.interpret(context)

    response = AnalyzeFeaturesResponse(
        analysis_id=uuid4().hex,
        created_at=datetime.now(timezone.utc),
        model=ModelInfo(
            name=prediction.model_name,
            version=prediction.model_version,
            simulated=prediction.simulated,
            inference_ms=prediction.inference_ms,
        ),
        signal=SignalSummary(
            score=prediction.score,
            band=prediction.band,
            quality_flags=list(prediction.quality_flags),
        ),
        interpretation=result.interpretation,
        notices=list(result.notices),
        is_medical_diagnosis=False,
        medical_disclaimer_ar=MEDICAL_DISCLAIMER_AR,
    )
    repository.save(response)
    logger.info(
        "analyze_completed band=%s simulated=%s evidence_available=%s",
        prediction.band.value,
        prediction.simulated,
        result.interpretation.evidence_available,
    )
    return response
