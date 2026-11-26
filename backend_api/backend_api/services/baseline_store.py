"""مخزن خط الأساس (Baseline) بواجهة قابلة للربط بمخزن دائم لاحقًا.

لا يفترض هذا الملف وجود أي خدمة خارجية. التنفيذات المتاحة:

* ``InMemoryBaselineStore`` — الافتراضي، داخل العملية، محدود الحجم.
* ``JsonFileBaselineStore`` — يفعّله المشغّل عبر ``BASELINE_STORE_PATH``
  (ملف JSONL على القرص)، ويصلح لبيئة تطوير واحدة.

أي تنفيذ يطابق ``BaselineStore`` (Redis، PostgreSQL، خدمة داخلية) يمكن ربطه
دون تغيير طبقة التوجيه أو المخططات.
"""

from __future__ import annotations

import json
import logging
import threading
import uuid
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol, runtime_checkable

from ..config import Settings
from ..errors import BaselineStoreUnavailableError
from ..schemas import BaselineRecord, BaselineRequest

logger = logging.getLogger(__name__)

LEGAL_NOTE_AR = (
    "خط الأساس مرجع مقارنة فقط، وليس تقييمًا طبيًا ولا حكمًا على الحالة الصحية."
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@runtime_checkable
class BaselineStore(Protocol):
    """عقد المخزن: حفظ خط أساس واسترجاعه بمعرّف مبهم."""

    name: str

    def save(self, request: BaselineRequest) -> BaselineRecord:  # pragma: no cover
        ...

    def get(self, subject_key: str) -> BaselineRecord | None:  # pragma: no cover
        ...


def _build_record(request: BaselineRequest, store_name: str) -> BaselineRecord:
    return BaselineRecord(
        record_id=uuid.uuid4().hex,
        subject_key=request.subject_key,
        captured_at=request.captured_at or _utcnow(),
        stored_at=_utcnow(),
        store=store_name,
        features=request.features,
    )


class InMemoryBaselineStore:
    """تخزين مؤقت داخل العملية؛ يُفقد عند إعادة التشغيل (مقصود وموثّق)."""

    name = "memory"

    def __init__(self, max_records: int = 2000) -> None:
        self._max = max(10, max_records)
        self._records: OrderedDict[str, BaselineRecord] = OrderedDict()
        self._lock = threading.Lock()

    def save(self, request: BaselineRequest) -> BaselineRecord:
        record = _build_record(request, self.name)
        with self._lock:
            self._records[record.subject_key] = record
            self._records.move_to_end(record.subject_key)
            while len(self._records) > self._max:
                self._records.popitem(last=False)
        logger.info("baseline_saved store=%s", self.name)
        return record

    def get(self, subject_key: str) -> BaselineRecord | None:
        with self._lock:
            return self._records.get(subject_key)


class JsonFileBaselineStore:
    """تخزين JSONL على القرص؛ أحدث سجل لكل معرّف هو المعتمد."""

    name = "json_file"

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        self._lock = threading.Lock()
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise BaselineStoreUnavailableError(
                "تعذّر تهيئة مسار تخزين خط الأساس."
            ) from exc

    def save(self, request: BaselineRequest) -> BaselineRecord:
        record = _build_record(request, self.name)
        try:
            with self._lock, self._path.open("a", encoding="utf-8") as handle:
                handle.write(record.model_dump_json() + "\n")
        except OSError as exc:
            logger.error("baseline_write_failed")
            raise BaselineStoreUnavailableError(
                "تعذّر حفظ خط الأساس في المخزن المحدد."
            ) from exc
        logger.info("baseline_saved store=%s", self.name)
        return record

    def get(self, subject_key: str) -> BaselineRecord | None:
        if not self._path.is_file():
            return None
        try:
            with self._lock, self._path.open("r", encoding="utf-8") as handle:
                lines = handle.readlines()
        except OSError:
            logger.error("baseline_read_failed")
            return None
        for line in reversed(lines):
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            if data.get("subject_key") != subject_key:
                continue
            try:
                return BaselineRecord.model_validate(data)
            except ValueError:
                logger.warning("baseline_record_invalid_skipped")
                continue
        return None


def build_baseline_store(settings: Settings) -> BaselineStore:
    """يربط المخزن الدائم إن حُدد مساره، وإلا يستخدم التخزين المؤقت."""
    if settings.baseline_store_path:
        logger.info("baseline_store=json_file")
        return JsonFileBaselineStore(settings.baseline_store_path)
    logger.info("baseline_store=memory")
    return InMemoryBaselineStore(settings.baseline_max_records)
