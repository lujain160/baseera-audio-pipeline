"""طبقة التوجيه (routers) والحقن (dependencies)."""

from .deps import AppContainer, build_container
from .routes_analyze import router as analyze_router
from .routes_baseline import router as baseline_router
from .routes_health import router as health_router
from .routes_report import router as report_router

__all__ = [
    "AppContainer",
    "analyze_router",
    "baseline_router",
    "build_container",
    "health_router",
    "report_router",
]
