"""مخططات Pydantic للطلبات والاستجابات."""

from .analysis import (
    AnalyzeFeaturesResponse,
    EvidenceInfo,
    EvidencePassage,
    Interpretation,
    ModelInfo,
    SignalBand,
    SignalSummary,
)
from .baseline import BaselineRecord, BaselineRequest, BaselineResponse
from .common import (
    MEDICAL_DISCLAIMER_AR,
    ErrorBody,
    ErrorDetail,
    ErrorResponse,
    Notice,
    Severity,
)
from .features import RecordingQuality, VocalFeatures
from .report import ReportRequest

__all__ = [
    "MEDICAL_DISCLAIMER_AR",
    "AnalyzeFeaturesResponse",
    "BaselineRecord",
    "BaselineRequest",
    "BaselineResponse",
    "ErrorBody",
    "ErrorDetail",
    "ErrorResponse",
    "EvidenceInfo",
    "EvidencePassage",
    "Interpretation",
    "ModelInfo",
    "Notice",
    "RecordingQuality",
    "ReportRequest",
    "Severity",
    "SignalBand",
    "SignalSummary",
    "VocalFeatures",
]
