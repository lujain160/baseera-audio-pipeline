"""إعدادات التطبيق المقروءة من متغيرات البيئة.

لا تُخزَّن أي أسرار داخل الشيفرة أو داخل الأمثلة. القيم الافتراضية مقصودة بحيث
يعمل التطبيق ويصرّح بوضوح بأن تكاملات نموذج التحليل ومحرك المعرفة *غير مهيأة*،
بدل الادعاء بإجراء تحليل حقيقي.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_FONT_PATH = BASE_DIR / "assets" / "fonts" / "DejaVuSans.ttf"

_TRUTHY = {"1", "true", "yes", "on"}


def _env_str(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    if value is None:
        return default
    value = value.strip()
    return value or default


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in _TRUTHY


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw.strip())
    except ValueError:
        return default


def _env_list(name: str) -> list[str]:
    raw = os.getenv(name)
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True, slots=True)
class Settings:
    """إعدادات ثابتة بعد القراءة من البيئة."""

    app_name: str = "Voice Insight API"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"
    api_prefix: str = ""
    docs_url: str = "/docs"
    openapi_url: str = "/openapi.json"
    cors_allow_origins: list[str] = field(default_factory=list)

    # --- تكامل نموذج التحليل (غير مهيأ افتراضيًا) ---
    analysis_model_url: str | None = None
    analysis_model_api_key: str | None = None
    analysis_model_timeout_sec: float = 10.0
    analysis_model_name: str = "external-analysis-model"

    # نموذج توضيحي صريح لعرض المسار كاملًا في بيئة التطوير فقط.
    enable_demo_analyzer: bool = False

    # --- تكامل محرك الاسترجاع / RAG (غير مهيأ افتراضيًا) ---
    retrieval_kb_path: str | None = None
    retrieval_top_k: int = 3
    interpretation_llm_url: str | None = None
    interpretation_llm_timeout_sec: float = 15.0

    # --- التخزين ---
    analysis_ttl_sec: int = 60 * 60 * 24
    analysis_max_records: int = 500
    baseline_store_path: str | None = None
    baseline_max_records: int = 2000

    # --- التقرير ---
    report_font_path: str = str(DEFAULT_FONT_PATH)
    report_organization: str = "منصة التحليل الصوتي"
    report_footer_note: str = (
        "هذا التقرير ملخص آلي غير تشخيصي، ولا يُغني عن تقييم مختص مؤهل."
    )

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            app_name=_env_str("APP_NAME", "Voice Insight API") or "Voice Insight API",
            app_version=_env_str("APP_VERSION", "0.1.0") or "0.1.0",
            environment=_env_str("APP_ENV", "development") or "development",
            log_level=(_env_str("LOG_LEVEL", "INFO") or "INFO").upper(),
            api_prefix=_env_str("API_PREFIX", "") or "",
            docs_url=_env_str("DOCS_URL", "/docs") or "/docs",
            openapi_url=_env_str("OPENAPI_URL", "/openapi.json") or "/openapi.json",
            cors_allow_origins=_env_list("CORS_ALLOW_ORIGINS"),
            analysis_model_url=_env_str("ANALYSIS_MODEL_URL"),
            analysis_model_api_key=_env_str("ANALYSIS_MODEL_API_KEY"),
            analysis_model_timeout_sec=_env_float("ANALYSIS_MODEL_TIMEOUT_SEC", 10.0),
            analysis_model_name=_env_str("ANALYSIS_MODEL_NAME", "external-analysis-model")
            or "external-analysis-model",
            enable_demo_analyzer=_env_bool("ENABLE_DEMO_ANALYZER", False),
            retrieval_kb_path=_env_str("RETRIEVAL_KB_PATH"),
            retrieval_top_k=max(1, _env_int("RETRIEVAL_TOP_K", 3)),
            interpretation_llm_url=_env_str("INTERPRETATION_LLM_URL"),
            interpretation_llm_timeout_sec=_env_float("INTERPRETATION_LLM_TIMEOUT_SEC", 15.0),
            analysis_ttl_sec=max(60, _env_int("ANALYSIS_TTL_SEC", 60 * 60 * 24)),
            analysis_max_records=max(10, _env_int("ANALYSIS_MAX_RECORDS", 500)),
            baseline_store_path=_env_str("BASELINE_STORE_PATH"),
            baseline_max_records=max(10, _env_int("BASELINE_MAX_RECORDS", 2000)),
            report_font_path=_env_str("REPORT_FONT_PATH", str(DEFAULT_FONT_PATH))
            or str(DEFAULT_FONT_PATH),
            report_organization=_env_str("REPORT_ORGANIZATION", "منصة التحليل الصوتي")
            or "منصة التحليل الصوتي",
            report_footer_note=_env_str(
                "REPORT_FOOTER_NOTE",
                "هذا التقرير ملخص آلي غير تشخيصي، ولا يُغني عن تقييم مختص مؤهل.",
            )
            or "هذا التقرير ملخص آلي غير تشخيصي، ولا يُغني عن تقييم مختص مؤهل.",
        )

    # --- أوصاف حالة التكاملات (تُستخدم في /health والتوثيق) ---
    @property
    def analysis_model_configured(self) -> bool:
        return bool(self.analysis_model_url) or self.enable_demo_analyzer

    @property
    def retrieval_configured(self) -> bool:
        if not self.retrieval_kb_path:
            return False
        return Path(self.retrieval_kb_path).is_file()

    @property
    def interpretation_llm_configured(self) -> bool:
        return bool(self.interpretation_llm_url)

    @property
    def baseline_persistent(self) -> bool:
        return bool(self.baseline_store_path)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """يرجع نسخة واحدة من الإعدادات (قابلة للتجاوز في الاختبارات عبر cache_clear)."""
    return Settings.from_env()
