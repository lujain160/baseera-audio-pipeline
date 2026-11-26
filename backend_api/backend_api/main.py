"""نقطة إنشاء تطبيق FastAPI وتجميع الطبقات.

التشغيل:
    uvicorn backend_api.main:app --reload

ملاحظة: لا يربط هذا التطبيق نموذج تحليل ولا قاعدة معرفة افتراضيًا؛ راجع
``backend_api/README.md`` لمعرفة متغيرات البيئة المطلوبة.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from . import __version__
from .api import analyze_router, baseline_router, build_container, health_router, report_router
from .config import Settings, get_settings
from .errors import register_exception_handlers
from .logging_utils import RequestContextMiddleware, configure_logging

logger = logging.getLogger(__name__)

_DESCRIPTION = """
واجهة خلفية لتحليل **خصائص صوتية مستخرجة مسبقًا** وصياغة تنبيه صحي مبسّط بالعربية
باستخدام محرك تفسير قائم على الاسترجاع المعزز بالتوليد (RAG).

### ما تفعله الخدمة
1. تتحقق من الخصائص الصوتية المرسلة بصيغة JSON (لا تُقبل ملفات صوتية خام).
2. تستدعي نموذج التحليل المهيأ (تكامل قابل للاستبدال).
3. تمرر النتيجة إلى محرك التفسير لصياغة ملخص عربي مبسّط ومطمئن.
4. تحفظ بيانات خط الأساس وتنشئ تقرير PDF غير تشخيصي.

### حدود إلزامية
* **لا تشخيص طبي** ولا بديل عن تقييم مختص مؤهل؛ كل استجابة تحمل
  `is_medical_diagnosis: false` وإخلاء مسؤولية.
* عند غياب نموذج التحليل تُرفض العملية بـ `503` ولا تُختلق أي نتيجة.
* عند غياب قاعدة المعرفة يُعلن ذلك في التنبيهات (`rag_not_configured`) ويُصاغ
  التفسير بقواعد عامة غير تشخيصية.

### صيغة الأخطاء
كل الأخطاء تُعاد بالشكل `{"error": {"code", "message_ar", "message_en", "details"}}`
مع `request_id` للتتبع.
"""

_TAGS_METADATA = [
    {
        "name": "Analysis",
        "description": "تحليل الخصائص الصوتية المستخرجة مسبقًا وتفسيرها.",
    },
    {
        "name": "Baseline",
        "description": "حفظ وقراءة بيانات خط الأساس عبر مخزن قابل للربط.",
    },
    {
        "name": "Report",
        "description": "إنشاء تقرير PDF غير تشخيصي من نتيجة تحليل متاحة.",
    },
    {"name": "Health", "description": "حالة الخدمة والتكاملات المهيأة."},
]


def create_app(settings: Settings | None = None) -> FastAPI:
    """ينشئ التطبيق ويحقن التبعيات (قابل للاستدعاء في الاختبارات بإعدادات مخصّصة)."""
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=_DESCRIPTION,
        docs_url=settings.docs_url,
        redoc_url=None,
        openapi_url=settings.openapi_url,
        openapi_tags=_TAGS_METADATA,
        license_info={"name": "Proprietary"},
        servers=[
            {"url": "http://127.0.0.1:8000", "description": "تطوير محلي"},
        ],
    )

    app.add_middleware(RequestContextMiddleware)
    if settings.cors_allow_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_allow_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type", "X-Request-ID"],
        )

    register_exception_handlers(app)

    prefix = settings.api_prefix.rstrip("/")
    app.include_router(health_router, prefix=prefix)
    app.include_router(analyze_router, prefix=prefix)
    app.include_router(baseline_router, prefix=prefix)
    app.include_router(report_router, prefix=prefix)

    app.state.settings = settings
    app.state.container = build_container(settings)

    @app.get("/", include_in_schema=False)
    async def root() -> RedirectResponse:
        return RedirectResponse(url=settings.docs_url)

    logger.info(
        "app_created version=%s env=%s analysis_model_configured=%s retrieval_configured=%s",
        __version__,
        settings.environment,
        settings.analysis_model_configured,
        settings.retrieval_configured,
    )
    if not settings.analysis_model_configured:
        logger.warning(
            "analysis_model_not_configured: POST /analyze-features will return 503 until "
            "ANALYSIS_MODEL_URL is set (or ENABLE_DEMO_ANALYZER=true for a local demo)."
        )
    if not settings.retrieval_configured:
        logger.warning(
            "retrieval_not_configured: interpretation falls back to generic non-diagnostic rules."
        )
    return app


app = create_app()
