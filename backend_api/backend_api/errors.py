"""استثناءات النطاق ومعالجات الأخطاء الموحّدة.

كل خطأ يُعاد بصيغة موحّدة: ``{"error": {...}}`` تحمل رمزًا ثابتًا ورسالة عربية
واضحة، دون كشف تفاصيل داخلية أو أسرار أو آثار مكدّس للعميل.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    """خطأ نطاق أساسي يُترجم إلى استجابة HTTP واضحة."""

    code = "internal_error"
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    message_ar = "حدث خطأ غير متوقع."
    message_en = "Unexpected error."

    def __init__(
        self,
        message_ar: str | None = None,
        *,
        message_en: str | None = None,
        status_code: int | None = None,
        details: list[dict] | None = None,
        hint_ar: str | None = None,
    ) -> None:
        super().__init__(message_ar or self.message_ar)
        self._message_ar = message_ar or self.message_ar
        self._message_en = message_en or self.message_en
        self._status_code = status_code or self.status_code
        self.details = details or []
        self.hint_ar = hint_ar

    @property
    def payload_message_ar(self) -> str:
        return self._message_ar

    def to_body(self) -> dict:
        body: dict = {
            "code": self.code,
            "message_ar": self._message_ar,
            "message_en": self._message_en,
        }
        if self.details:
            body["details"] = self.details
        if self.hint_ar:
            body["hint_ar"] = self.hint_ar
        body["is_medical_diagnosis"] = False
        return {"error": body}


class InvalidRequestError(AppError):
    code = "invalid_request"
    status_code = status.HTTP_400_BAD_REQUEST
    message_ar = "الطلب غير صالح."
    message_en = "Invalid request."


class AnalysisModelNotConfiguredError(AppError):
    """يُرفع عندما لا يوجد نموذج تحليل مهيأ في هذه البيئة."""

    code = "analysis_model_not_configured"
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    message_ar = "نموذج التحليل غير مهيأ في هذه البيئة، لذلك لم يُنفَّذ أي تحليل."
    message_en = "Analysis model is not configured; no analysis was performed."
    hint_ar = (
        "اضبط ANALYSIS_MODEL_URL أو فعّل ENABLE_DEMO_ANALYZER للعرض التوضيحي. "
        "لا تُعاد أي نتيجة تحليل عند غياب النموذج."
    )


class AnalysisModelFailedError(AppError):
    code = "analysis_model_failed"
    status_code = status.HTTP_502_BAD_GATEWAY
    message_ar = "تعذّر الحصول على نتيجة من نموذج التحليل."
    message_en = "The analysis model failed to return a result."
    hint_ar = "أعد المحاولة لاحقًا، وتحقّق من توفر خدمة النموذج وصلاحية مفاتيحها."


class AnalysisNotFoundError(AppError):
    code = "analysis_not_found"
    status_code = status.HTTP_404_NOT_FOUND
    message_ar = "لا توجد نتيجة تحليل محفوظة بهذا المعرّف."
    message_en = "No stored analysis matches the given id."
    hint_ar = "نفّذ POST /analyze-features أولًا، أو أرسل بيانات التحليل مباشرة في الطلب."


class BaselineNotFoundError(AppError):
    code = "baseline_not_found"
    status_code = status.HTTP_404_NOT_FOUND
    message_ar = "لا يوجد خط أساس محفوظ لهذا المعرّف."
    message_en = "No baseline stored for this identifier."


class BaselineStoreUnavailableError(AppError):
    code = "baseline_store_unavailable"
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    message_ar = "مخزن خط الأساس غير متاح حاليًا."
    message_en = "Baseline store is unavailable."


class ReportGenerationError(AppError):
    code = "report_generation_failed"
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    message_ar = "تعذّر إنشاء ملف التقرير."
    message_en = "Report generation failed."
    hint_ar = "تحقّق من توفر ملف الخط العربي (REPORT_FONT_PATH) وصلاحية بيانات التقرير."


class ReportDataIncompleteError(AppError):
    code = "report_data_incomplete"
    status_code = 422
    message_ar = "بيانات التقرير غير مكتملة: يجب توفير معرّف تحليل صالح أو كائن تحليل كامل."
    message_en = "Incomplete report data."


# --------------------------------------------------------------------------- #
# المعالجات
# --------------------------------------------------------------------------- #
def _error_response(
    request: Request,
    status_code: int,
    body: dict,
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    if request_id:
        body["error"]["request_id"] = request_id
    return JSONResponse(status_code=status_code, content=body)


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    log = logger.warning if exc.status_code < 500 else logger.error
    log(
        "app_error code=%s status=%s path=%s",
        exc.code,
        exc._status_code,
        request.url.path,
    )
    return _error_response(request, exc._status_code, exc.to_body())


async def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    details = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error.get("loc", ()) if part != "body")
        details.append(
            {
                "field": location or None,
                "type": error.get("type", "value_error"),
                "message_ar": _translate_validation_message(error),
            }
        )
    body = {
        "error": {
            "code": "validation_error",
            "message_ar": "بيانات الطلب غير صالحة. راجع الحقول المذكورة في التفاصيل.",
            "message_en": "Request payload failed validation.",
            "details": details,
            "is_medical_diagnosis": False,
        }
    }
    logger.info("validation_error path=%s fields=%s", request.url.path, len(details))
    return _error_response(request, 422, body)


def _translate_validation_message(error: dict) -> str:
    """رسالة عربية مختصرة للمستخدم دون كشف تفاصيل داخلية."""
    error_type = error.get("type", "")
    context = error.get("ctx") or {}
    if error_type == "missing":
        return "هذا الحقل مطلوب."
    if error_type == "extra_forbidden":
        return "حقل غير معروف؛ لا يُقبل إلا الحقول المعرّفة في المخطط."
    if error_type == "greater_than":
        return f"القيمة يجب أن تكون أكبر من {context.get('gt')}."
    if error_type == "greater_than_equal":
        return f"القيمة يجب أن تكون أكبر من أو تساوي {context.get('ge')}."
    if error_type == "less_than":
        return f"القيمة يجب أن تكون أصغر من {context.get('lt')}."
    if error_type == "less_than_equal":
        return f"القيمة يجب أن تكون أصغر من أو تساوي {context.get('le')}."
    if error_type in {"list_too_short", "list_too_long"}:
        return "عدد العناصر خارج الحدود المسموح بها."
    if error_type in {"string_too_short", "too_short"}:
        return "النص أقصر من الحد المسموح."
    if error_type in {"string_too_long", "too_long"}:
        return "النص أطول من الحد المسموح."
    if error_type == "string_pattern_mismatch":
        return "الصيغة غير مطابقة للنمط المطلوب."
    if error_type in {"enum", "literal_error"}:
        return "القيمة غير مسموحة؛ اختر إحدى القيم المعرّفة."
    if error_type in {"float_parsing", "int_parsing", "float_type", "int_type"}:
        return "القيمة يجب أن تكون رقمًا صالحًا."
    if error_type == "value_error":
        return str(error.get("msg", "")).removeprefix("Value error, ") or "قيمة غير صالحة."
    return str(error.get("msg", "قيمة غير صالحة."))


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    body = {
        "error": {
            "code": f"http_{exc.status_code}",
            "message_ar": "المسار أو الطريقة غير متاحة.",
            "message_en": str(exc.detail),
            "is_medical_diagnosis": False,
        }
    }
    return _error_response(request, exc.status_code, body)


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled_exception path=%s", request.url.path)
    body = {
        "error": {
            "code": "internal_error",
            "message_ar": "حدث خطأ داخلي غير متوقع. لم يُنفَّذ أي تشخيص.",
            "message_en": "Unexpected internal error.",
            "is_medical_diagnosis": False,
        }
    }
    return _error_response(request, status.HTTP_500_INTERNAL_SERVER_ERROR, body)


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, app_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)
