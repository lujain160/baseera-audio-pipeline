"""مستودع نتائج التحليل بهدف تمكين ``POST /report/pdf`` من العمل بالمعرّف.

التخزين مؤقت داخل العملية (LRU محدود + صلاحية زمنية). عند الحاجة إلى تخزين دائم
تُستبدل هذه الفئة بأخرى تطابق نفس الواجهة دون تغيير نقاط الاتصال.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict

from ..schemas import AnalyzeFeaturesResponse

logger = logging.getLogger(__name__)


class AnalysisRepository:
    """حفظ واسترجاع نتائج التحليل بمعرّفها."""

    name = "memory"

    def __init__(self, ttl_sec: int = 86400, max_records: int = 500) -> None:
        self._ttl = max(60, ttl_sec)
        self._max = max(10, max_records)
        self._records: OrderedDict[str, tuple[float, AnalyzeFeaturesResponse]] = OrderedDict()
        self._lock = threading.Lock()

    def save(self, record: AnalyzeFeaturesResponse) -> None:
        with self._lock:
            self._records[record.analysis_id] = (time.monotonic(), record)
            self._records.move_to_end(record.analysis_id)
            self._evict_locked()
        logger.info("analysis_stored id_len=%s", len(record.analysis_id))

    def get(self, analysis_id: str) -> AnalyzeFeaturesResponse | None:
        with self._lock:
            self._evict_locked()
            entry = self._records.get(analysis_id)
            return entry[1] if entry else None

    def _evict_locked(self) -> None:
        now = time.monotonic()
        expired = [
            key
            for key, (stored_at, _) in self._records.items()
            if now - stored_at > self._ttl
        ]
        for key in expired:
            self._records.pop(key, None)
        while len(self._records) > self._max:
            self._records.popitem(last=False)
