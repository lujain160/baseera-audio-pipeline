"""تكامل نموذج التحليل الصوتي.

التصميم يعتمد على واجهة ``AnalysisModel`` قابلة للاستبدال والاختبار:

* ``UnconfiguredAnalysisModel`` — السلوك الافتراضي: يرفض التحليل بوضوح (503)
  ولا يختلق أي نتيجة. هذا هو الحال ما لم يضبط المشغّل تكاملًا حقيقيًا.
* ``HttpAnalysisModel`` — يستدعي خدمة نموذج خارجية عبر ``ANALYSIS_MODEL_URL``.
* ``DemoHeuristicAnalyzer`` — بديل توضيحي **معطّل افتراضيًا**، يُستخدم فقط عبر
  ``ENABLE_DEMO_ANALYZER=true`` لعرض المسار كاملًا في التطوير، ويُوسم صراحةً
  بأن نتيجته محاكاة.

لا يوجد في هذا المستودع نموذج تحليل مدرَّب، ولا يُدَّعى وجوده.
"""

from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

import httpx

from ..config import Settings
from ..errors import AnalysisModelFailedError, AnalysisModelNotConfiguredError
from ..schemas import SignalBand
from ..schemas.features import VocalFeatures

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ModelPrediction:
    """خرج موحّد من أي نموذج تحليل، بصرف النظر عن تقنيته."""

    score: float
    band: SignalBand
    model_name: str
    model_version: str
    inference_ms: float | None = None
    quality_flags: tuple[str, ...] = field(default_factory=tuple)
    simulated: bool = False

    def __post_init__(self) -> None:
        if not 0.0 <= self.score <= 1.0:
            raise ValueError("score must be within [0, 1]")


@runtime_checkable
class AnalysisModel(Protocol):
    """واجهة نموذج التحليل؛ أي تنفيذ يطابقها يمكن ربطه دون تغيير التوجيه."""

    name: str

    async def analyze(self, features: VocalFeatures) -> ModelPrediction:  # pragma: no cover
        ...


class UnconfiguredAnalysisModel:
    """تنفيذ افتراضي صريح: لا تحليل دون نموذج مهيأ."""

    name = "unconfigured-analysis-model"

    async def analyze(self, features: VocalFeatures) -> ModelPrediction:
        logger.warning("analysis_model_unconfigured core_fields=%s", len(features.provided_core_fields()))
        raise AnalysisModelNotConfiguredError()


class HttpAnalysisModel:
    """يستدعي خدمة نموذج تحليل خارجية تتوقع JSON وتعيد ``score`` و``band``.

    العقد المتوقع من الخدمة الخارجية::

        POST {ANALYSIS_MODEL_URL}
        {"features": {...}, "schema_version": "2"}

        -> 200 {"score": 0.34, "band": "moderate",
                "model_version": "1.4.0", "quality_flags": ["low_snr"]}

    The optional context is forwarded, while client identifiers and local
    deletion assertions are deliberately excluded.
    المفتاح، إن وُجد، يُرسل في ترويسة ``Authorization`` ولا يُسجَّل أبدًا.
    """

    name = "http-analysis-model"

    def __init__(self, settings: Settings) -> None:
        if not settings.analysis_model_url:
            raise AnalysisModelNotConfiguredError()
        self._url = settings.analysis_model_url
        self._api_key = settings.analysis_model_api_key
        self._timeout = settings.analysis_model_timeout_sec
        self._model_name = settings.analysis_model_name
        self.name = self._model_name

    async def analyze(self, features: VocalFeatures) -> ModelPrediction:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        payload = {
            "features": features.model_dump(
                exclude_none=True,
                exclude={"audio_deleted_locally", "user_id"},
                mode="json",
            ),
            "schema_version": "2",
        }
        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(self._url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            logger.error("analysis_model_timeout timeout_sec=%s", self._timeout)
            raise AnalysisModelFailedError(
                "انتهت مهلة انتظار نموذج التحليل دون استجابة.",
                hint_ar="أعد المحاولة لاحقًا أو ارفع ANALYSIS_MODEL_TIMEOUT_SEC.",
            ) from exc
        except httpx.HTTPError as exc:
            logger.error("analysis_model_transport_error type=%s", type(exc).__name__)
            raise AnalysisModelFailedError(
                "تعذّر الاتصال بخدمة نموذج التحليل."
            ) from exc

        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        if response.status_code >= 400:
            logger.error("analysis_model_http_error status=%s", response.status_code)
            raise AnalysisModelFailedError(
                f"خدمة نموذج التحليل أعادت حالة {response.status_code}."
            )

        try:
            body = response.json()
            score = float(body["score"])
        except (ValueError, KeyError, TypeError) as exc:
            logger.error("analysis_model_invalid_payload")
            raise AnalysisModelFailedError(
                "استجابة نموذج التحليل غير صالحة: الحقل `score` مفقود أو غير رقمي."
            ) from exc

        if not math.isfinite(score) or not 0.0 <= score <= 1.0:
            logger.error("analysis_model_score_out_of_range")
            raise AnalysisModelFailedError(
                "استجابة نموذج التحليل غير صالحة: `score` يجب أن يقع بين 0 و1."
            )

        band = _coerce_band(body.get("band"), score)
        flags = body.get("quality_flags") or []
        if not isinstance(flags, list):
            flags = []

        return ModelPrediction(
            score=score,
            band=band,
            model_name=self._model_name,
            model_version=str(body.get("model_version") or "unknown"),
            inference_ms=elapsed_ms,
            quality_flags=tuple(str(flag) for flag in flags if isinstance(flag, str)),
            simulated=False,
        )


class DemoHeuristicAnalyzer:
    """بديل توضيحي صريح مبني على عتبات تقريبية، وليس نموذجًا سريريًا.

    يُفعَّل فقط عند ``ENABLE_DEMO_ANALYZER=true``. كل خرج يحمل ``simulated=True``
    وتنبيهًا ظاهرًا في الاستجابة، ولا يُقصد به أي دلالة تشخيصية.
    """

    name = "demo-heuristic-analyzer"
    version = "demo-0.1"

    async def analyze(self, features: VocalFeatures) -> ModelPrediction:
        contributions: list[float] = []
        flags: list[str] = []

        if features.jitter_local_pct is not None:
            contributions.append(_ramp(features.jitter_local_pct, 0.8, 3.0))
        if features.shimmer_local_pct is not None:
            contributions.append(_ramp(features.shimmer_local_pct, 3.0, 9.0))
        if features.hnr_db is not None:
            contributions.append(_ramp(18.0 - features.hnr_db, 0.0, 12.0))
        if features.pause_ratio is not None:
            contributions.append(_ramp(features.pause_ratio, 0.2, 0.55))

        quality = features.recording_quality
        if quality is not None:
            if quality.snr_db is not None and quality.snr_db < 15:
                flags.append("low_snr")
            if quality.clipping_ratio is not None and quality.clipping_ratio > 0.01:
                flags.append("clipping_detected")
        if features.duration_sec < 3.0:
            flags.append("short_recording")

        if not contributions:
            return ModelPrediction(
                score=0.5,
                band=SignalBand.indeterminate,
                model_name=self.name,
                model_version=self.version,
                quality_flags=tuple(flags),
                simulated=True,
            )

        score = round(sum(contributions) / len(contributions), 4)
        return ModelPrediction(
            score=score,
            band=band_from_score(score),
            model_name=self.name,
            model_version=self.version,
            inference_ms=0.0,
            quality_flags=tuple(flags),
            simulated=True,
        )


def _ramp(value: float, low: float, high: float) -> float:
    """يحوّل قيمة إلى نسبة بين 0 و1 ضمن نطاق تقريبي (أداة عرض فقط)."""
    if high <= low:
        return 0.0
    return min(1.0, max(0.0, (value - low) / (high - low)))


def band_from_score(score: float) -> SignalBand:
    """تصنيف عام للدرجة، لا يحمل دلالة مرضية."""
    if score < 0.34:
        return SignalBand.low
    if score < 0.67:
        return SignalBand.moderate
    return SignalBand.high


def _coerce_band(raw: object, score: float) -> SignalBand:
    if isinstance(raw, str):
        try:
            return SignalBand(raw.strip().lower())
        except ValueError:
            logger.warning("analysis_model_unknown_band")
    return band_from_score(score)


def build_analysis_model(settings: Settings) -> AnalysisModel:
    """يبني تنفيذ النموذج وفق الإعدادات دون اختلاق أي تكامل."""
    if settings.enable_demo_analyzer:
        logger.warning("using_demo_analyzer simulated=true")
        return DemoHeuristicAnalyzer()
    if settings.analysis_model_url:
        return HttpAnalysisModel(settings)
    return UnconfiguredAnalysisModel()
