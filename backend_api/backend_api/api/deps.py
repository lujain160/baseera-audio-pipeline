"""حاوية التبعيات وحقنها في نقاط الاتصال.

تُبنى التبعيات مرة واحدة عند إنشاء التطبيق وتُخزَّن في ``app.state.container``،
ما يسمح باستبدال أي مكوّن (نموذج، مسترجع، مخزن) في الاختبارات دون تعديل التوجيه.
"""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request

from ..config import Settings, get_settings
from ..services import (
    AnalysisModel,
    AnalysisRepository,
    BaselineStore,
    InterpretationEngine,
    Retriever,
    build_analysis_model,
    build_baseline_store,
    build_interpretation_engine,
    build_retriever,
)


@dataclass(slots=True)
class AppContainer:
    """مجموعة المكوّنات القابلة للاستبدال."""

    settings: Settings
    analyzer: AnalysisModel
    retriever: Retriever
    interpreter: InterpretationEngine
    baseline_store: BaselineStore
    analyses: AnalysisRepository


def build_container(settings: Settings | None = None) -> AppContainer:
    settings = settings or get_settings()
    retriever = build_retriever(settings)
    return AppContainer(
        settings=settings,
        analyzer=build_analysis_model(settings),
        retriever=retriever,
        interpreter=build_interpretation_engine(settings, retriever),
        baseline_store=build_baseline_store(settings),
        analyses=AnalysisRepository(
            ttl_sec=settings.analysis_ttl_sec, max_records=settings.analysis_max_records
        ),
    )


# --- مقدمات التبعية (dependencies) ---
def get_container(request: Request) -> AppContainer:
    container = getattr(request.app.state, "container", None)
    if container is None:  # pragma: no cover - يحدث فقط عند بناء خاطئ للتطبيق
        container = build_container()
        request.app.state.container = container
    return container


def get_app_settings(request: Request) -> Settings:
    return get_container(request).settings


def get_analyzer(request: Request) -> AnalysisModel:
    return get_container(request).analyzer


def get_interpreter(request: Request) -> InterpretationEngine:
    return get_container(request).interpreter


def get_baseline_store(request: Request) -> BaselineStore:
    return get_container(request).baseline_store


def get_analysis_repository(request: Request) -> AnalysisRepository:
    return get_container(request).analyses
