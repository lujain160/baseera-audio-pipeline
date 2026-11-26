"""نقطة الاتصال: POST /baseline

يستقبل بيانات خط الأساس ويحفظها في المخزن المهيأ ويعيد السجل المحفوظ. التخزين
معرّف عبر واجهة ``BaselineStore``: التخزين المؤقت داخل العملية افتراضيًا، أو ملف
JSONL عند ضبط ``BASELINE_STORE_PATH``، وأي مخزن دائم لاحقًا يُربط بنفس الواجهة.
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Path, status

from ..errors import BaselineNotFoundError
from ..schemas import (
    BaselineRecord,
    BaselineRequest,
    BaselineResponse,
    ErrorResponse,
)
from ..services import BaselineStore
from ..services.baseline_store import LEGAL_NOTE_AR
from .deps import get_baseline_store

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Baseline"])

_BASELINE_EXAMPLE_REQUEST = {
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

_BASELINE_EXAMPLE_RESPONSE = {
    "baseline": {
        "record_id": "b41d0f6c9e2a4d0e8b7c5a1f2d3e4c5b",
        "subject_key": "subject_7f3a9c21",
        "captured_at": "2026-11-20T09:15:00Z",
        "stored_at": "2026-11-20T09:15:04Z",
        "store": "memory",
        "features": _BASELINE_EXAMPLE_REQUEST["features"],
    },
    "note_ar": LEGAL_NOTE_AR,
    "is_medical_diagnosis": False,
}


@router.post(
    "/baseline",
    response_model=BaselineResponse,
    status_code=status.HTTP_201_CREATED,
    summary="حفظ بيانات خط الأساس",
    description=(
        "يحفظ خط أساس (تسجيل مرجعي) لمعرّف مستخدم **مبهم** ويعيد السجل المحفوظ.\n\n"
        "* يُرفض أي `subject_key` لا يطابق النمط `^[A-Za-z0-9][A-Za-z0-9._-]{7,63}$` "
        "لمنع إرسال أسماء أو بريد إلكتروني أو أرقام هوية.\n"
        "* خط الأساس مرجع مقارنة فقط وليس تقييمًا طبيًا.\n"
        "* المخزن الافتراضي مؤقت داخل العملية (`memory`) ويُفقد عند إعادة التشغيل؛ "
        "ضبط `BASELINE_STORE_PATH` يفعّل تخزينًا في ملف JSONL.\n\n"
        "**رموز الحالات**: `201` تم الحفظ، `422` بيانات غير صالحة أو معرّف غير مطابق للنمط، "
        "`503` المخزن غير متاح."
    ),
    response_description="السجل المحفوظ في مخزن خط الأساس",
    responses={
        201: {
            "description": "تم حفظ خط الأساس",
            "content": {"application/json": {"example": _BASELINE_EXAMPLE_RESPONSE}},
        },
        422: {
            "model": ErrorResponse,
            "description": "بيانات غير صالحة",
            "content": {
                "application/json": {
                    "example": {
                        "error": {
                            "code": "validation_error",
                            "message_ar": "بيانات الطلب غير صالحة. راجع الحقول المذكورة في التفاصيل.",
                            "details": [
                                {
                                    "field": "subject_key",
                                    "type": "string_pattern_mismatch",
                                    "message_ar": "الصيغة غير مطابقة للنمط المطلوب.",
                                }
                            ],
                            "is_medical_diagnosis": False,
                        }
                    }
                }
            },
        },
        503: {
            "model": ErrorResponse,
            "description": "مخزن خط الأساس غير متاح",
            "content": {
                "application/json": {
                    "example": {
                        "error": {
                            "code": "baseline_store_unavailable",
                            "message_ar": "مخزن خط الأساس غير متاح حاليًا.",
                            "message_en": "Baseline store is unavailable.",
                            "is_medical_diagnosis": False,
                        }
                    }
                }
            },
        },
    },
)
async def create_baseline(
    payload: Annotated[BaselineRequest, ...],
    store: Annotated[BaselineStore, Depends(get_baseline_store)],
) -> BaselineResponse:
    """يحفظ خط الأساس ويعيده مع توضيح دلالته."""
    record = store.save(payload)
    logger.info("baseline_accepted store=%s", getattr(store, "name", "unknown"))
    return BaselineResponse(
        baseline=record,
        note_ar=LEGAL_NOTE_AR,
        is_medical_diagnosis=False,
    )


@router.get(
    "/baseline/{subject_key}",
    response_model=BaselineResponse,
    summary="قراءة خط أساس محفوظ",
    description=(
        "يعيد أحدث خط أساس محفوظ لمعرّف مبهم. يعيد `404` إذا لم يوجد سجل. "
        "القراءة متاحة بقدر توفر المخزن المهيأ؛ لا تُعاد أي بيانات شخصية."
    ),
    responses={
        404: {
            "model": ErrorResponse,
            "description": "لا يوجد خط أساس بهذا المعرّف",
            "content": {
                "application/json": {
                    "example": {
                        "error": {
                            "code": "baseline_not_found",
                            "message_ar": "لا يوجد خط أساس محفوظ لهذا المعرّف.",
                            "message_en": "No baseline stored for this identifier.",
                            "is_medical_diagnosis": False,
                        }
                    }
                }
            },
        }
    },
)
async def read_baseline(
    subject_key: Annotated[
        str,
        Path(
            min_length=8,
            max_length=64,
            pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{7,63}$",
            description="معرّف المستخدم المبهم المستخدم عند الحفظ.",
        ),
    ],
    store: Annotated[BaselineStore, Depends(get_baseline_store)],
) -> BaselineResponse:
    record: BaselineRecord | None = store.get(subject_key)
    if record is None:
        raise BaselineNotFoundError()
    return BaselineResponse(
        baseline=record, note_ar=LEGAL_NOTE_AR, is_medical_diagnosis=False
    )
