"""أدوات السجلات ومعرّف الطلب.

قواعد السلامة المتبعة:
* لا تُسجَّل حمولات الطلبات ولا الخصائص الصوتية ولا أي معرّف شخصي خام.
* يُسجَّل فقط: المسار، الحالة، الزمن، عدّاد الحقول، وبصمة مختصرة لمعرّف المستخدم.
"""

from __future__ import annotations

import hashlib
import logging
import time
import uuid
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

_request_id_ctx: ContextVar[str | None] = ContextVar("request_id", default=None)


def get_request_id() -> str | None:
    return _request_id_ctx.get()


def new_request_id() -> str:
    return uuid.uuid4().hex[:12]


def pseudonymize(value: str | None) -> str | None:
    """بصمة قصيرة غير قابلة للعكس تُستخدم في السجلات بدل المعرّفات الخام."""
    if not value:
        return None
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:10]
    return f"sha256:{digest}"


def configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


class RequestContextMiddleware(BaseHTTPMiddleware):
    """يضيف معرّف طلب ويقيس زمن المعالجة دون تسجيل أي محتوى."""

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID") or new_request_id()
        request.state.request_id = request_id
        token = _request_id_ctx.set(request_id)
        started = time.perf_counter()
        logger = logging.getLogger("backend_api.access")
        try:
            response = await call_next(request)
        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000
            _request_id_ctx.reset(token)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "method=%s path=%s status=%s duration_ms=%.1f request_id=%s",
            request.method,
            request.url.path,
            getattr(response, "status_code", "-"),
            elapsed_ms,
            request_id,
        )
        return response
