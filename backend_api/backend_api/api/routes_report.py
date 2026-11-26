"""نقطة الاتصال: POST /report/pdf

ينشئ تقرير PDF من نتيجة تحليل متاحة (بمعرّف محفوظ أو بكائن تحليل مضمّن) ويعيده
كتنزيل مباشر. التقرير غير تشخيصي ويوضّح حدوده في كل صفحة.
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Response, status
from fastapi.concurrency import run_in_threadpool

from ..config import Settings
from ..errors import AnalysisNotFoundError, ReportDataIncompleteError
from ..schemas import AnalyzeFeaturesResponse, ErrorResponse, ReportRequest
from ..services import AnalysisRepository, build_report_pdf
from .deps import get_analysis_repository, get_app_settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Report"])


@router.post(
    "/report/pdf",
    status_code=status.HTTP_200_OK,
    summary="إنشاء تقرير PDF لنتيجة تحليل",
    description=(
        "ينشئ ملف PDF عربيًا من نتيجة تحليل متاحة ويعيده كتنزيل "
        "(`Content-Disposition: attachment`).\n\n"
        "**مصدر البيانات** — يجب تقديم أحد الخيارين فقط:\n"
        "* `analysis_id`: معرّف ناتج عن `POST /analyze-features` وما زال محفوظًا.\n"
        "* `analysis`: كائن التحليل كاملًا، لمن ليس لديه تخزين مشترك.\n\n"
        "**رموز الحالات**\n"
        "* `200` ملف PDF جاهز للتنزيل.\n"
        "* `404` لا يوجد تحليل محفوظ بهذا المعرّف.\n"
        "* `422` بيانات التقرير غير مكتملة أو غير صالحة (مثل تقديم المصدرين معًا أو عدم تقديم أي منهما).\n"
        "* `500` تعذّر إنشاء الملف (مثل غياب خط التقرير أو فشل محرك التوليد)."
    ),
    response_class=Response,
    responses={
        200: {
            "description": "ملف PDF جاهز للتنزيل (غير تشخيصي)",
            "content": {
                "application/pdf": {
                    "schema": {"type": "string", "format": "binary"},
                }
            },
            "headers": {
                "Content-Disposition": {
                    "description": "attachment; filename=voice-analysis-report-<analysis_id>.pdf",
                    "schema": {"type": "string"},
                }
            },
        },
        404: {
            "model": ErrorResponse,
            "description": "لا يوجد تحليل محفوظ بهذا المعرّف",
            "content": {
                "application/json": {
                    "example": {
                        "error": {
                            "code": "analysis_not_found",
                            "message_ar": "لا توجد نتيجة تحليل محفوظة بهذا المعرّف.",
                            "message_en": "No stored analysis matches the given id.",
                            "hint_ar": "نفّذ POST /analyze-features أولًا أو أرسل بيانات التحليل مباشرة.",
                            "is_medical_diagnosis": False,
                        }
                    }
                }
            },
        },
        422: {
            "model": ErrorResponse,
            "description": "بيانات التقرير غير مكتملة أو غير صالحة",
            "content": {
                "application/json": {
                    "example": {
                        "error": {
                            "code": "validation_error",
                            "message_ar": "بيانات الطلب غير صالحة. راجع الحقول المذكورة في التفاصيل.",
                            "details": [
                                {
                                    "field": None,
                                    "type": "value_error",
                                    "message_ar": "يجب تقديم أحد المصدرين فقط: `analysis_id` أو `analysis` (وليست الاثنين معًا).",
                                }
                            ],
                            "is_medical_diagnosis": False,
                        }
                    }
                }
            },
        },
        500: {
            "model": ErrorResponse,
            "description": "تعذّر إنشاء التقرير",
            "content": {
                "application/json": {
                    "example": {
                        "error": {
                            "code": "report_generation_failed",
                            "message_ar": "تعذّر إنشاء ملف التقرير.",
                            "message_en": "Report generation failed.",
                            "hint_ar": "تحقّق من توفر ملف الخط العربي (REPORT_FONT_PATH).",
                            "is_medical_diagnosis": False,
                        }
                    }
                }
            },
        },
    },
)
async def create_report_pdf(
    payload: Annotated[
        ReportRequest,
        Body(description="مصدر نتيجة التحليل المطلوب تحويلها إلى تقرير PDF."),
    ],
    repository: Annotated[AnalysisRepository, Depends(get_analysis_repository)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> Response:
    """يحل مصدر البيانات ثم يبني التقرير ويعيده كتنزيل."""
    analysis: AnalyzeFeaturesResponse | None = None
    if payload.analysis_id:
        analysis = repository.get(payload.analysis_id)
        if analysis is None:
            logger.info("report_requested_unknown_analysis")
            raise AnalysisNotFoundError()
    else:
        analysis = payload.analysis

    if analysis is None:  # احتياط: يغطيه التحقق في المخطط
        raise ReportDataIncompleteError()

    if not analysis.interpretation.summary_ar.strip():
        raise ReportDataIncompleteError("لا يمكن إنشاء تقرير دون ملخص تفسيري.")

    pdf_bytes, filename = await run_in_threadpool(build_report_pdf, analysis, settings)

    logger.info("report_generated bytes_bucket=%s", _size_bucket(len(pdf_bytes)))
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Report-Disclaimer": "non-diagnostic",
        },
    )


def _size_bucket(size: int) -> str:
    """يُسجَّل حجم تقريبي فقط لتجنّب تفاصيل غير لازمة."""
    if size < 50_000:
        return "<50KB"
    if size < 250_000:
        return "50-250KB"
    return ">250KB"
