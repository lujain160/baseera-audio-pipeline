"""طبقة الاسترجاع (R) في محرك RAG.

**لا يشحن هذا المستودع أي قاعدة معرفة طبية.** الطبقة تعرّف واجهة ``Retriever``
قابلة للربط بمخزن حقيقي، مع تنفيذين:

* ``UnconfiguredRetriever`` — الافتراضي: يعلن صراحةً أن الاسترجاع غير مهيأ
  (``available=False``) بدل اختلاق مقاطع مرجعية.
* ``JsonlKnowledgeBaseRetriever`` — يقرأ ملف JSONL يوفّره المشغّل عبر
  ``RETRIEVAL_KB_PATH``؛ لا يُفعَّل إلا إذا كان الملف موجودًا.

صيغة كل سطر في ملف المعرفة الذي يوفّره المشغّل::

    {"id": "...", "title": "...", "text": "...", "source": "...", "url": null,
     "tags": ["voice", "quality"]}
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, runtime_checkable

from ..config import Settings

logger = logging.getLogger(__name__)

_STOPWORDS = {
    "من", "في", "على", "عن", "إلى", "الى", "التي", "الذي", "هذا", "هذه", "أن", "ان",
    "the", "and", "for", "with", "that", "this", "of", "to", "a", "is", "are",
}
_TOKEN_RE = re.compile(r"[\w\u0600-\u06FF]+", re.UNICODE)


@dataclass(frozen=True, slots=True)
class RetrievalQuery:
    """استعلام مبني على ملخص النتيجة فقط، دون أي بيانات شخصية."""

    band: str
    score: float
    quality_flags: tuple[str, ...] = ()
    core_fields: tuple[str, ...] = ()
    language: str = "ar"

    def search_terms(self) -> set[str]:
        terms: set[str] = {self.band, "voice", "vocal", "voice quality"}
        if self.band in {"moderate", "high"}:
            terms.update({"hoarseness", "dysphonia", "voice assessment"})
        if self.band == "low":
            terms.update({"normal voice", "reassurance", "voice health"})
        for flag in self.quality_flags:
            terms.update({flag, flag.replace("_", " ")})
        terms.update(name.split("_")[0] for name in self.core_fields)
        return {term.lower() for term in terms if term}


@dataclass(frozen=True, slots=True)
class RetrievedPassage:
    id: str
    text: str
    title: str | None = None
    source: str | None = None
    url: str | None = None


@dataclass(frozen=True, slots=True)
class RetrievalOutcome:
    """نتيجة الاسترجاع: متاح؟ ومن أي محرك؟ وبأي مقاطع؟"""

    available: bool
    retriever: str
    passages: tuple[RetrievedPassage, ...] = field(default_factory=tuple)
    reason_code: str | None = None

    @property
    def has_passages(self) -> bool:
        return bool(self.passages)


@runtime_checkable
class Retriever(Protocol):
    name: str

    async def retrieve(self, query: RetrievalQuery) -> RetrievalOutcome:  # pragma: no cover
        ...


class UnconfiguredRetriever:
    """لا قاعدة معرفة مهيأة: يعلن ذلك بوضوح ولا يخترع مراجع."""

    name = "unconfigured"

    async def retrieve(self, query: RetrievalQuery) -> RetrievalOutcome:
        logger.info("retrieval_unconfigured band=%s", query.band)
        return RetrievalOutcome(
            available=False,
            retriever=self.name,
            passages=(),
            reason_code="rag_not_configured",
        )


class JsonlKnowledgeBaseRetriever:
    """استرجاع معجمي بسيط من ملف JSONL يوفّره المشغّل.

    هذا تنفيذ مرجعي للربط، وليس قاعدة معرفة. جودة الاسترجاع تتبع جودة الملف
    الذي يوفّره المشغّل. أي خطأ في الملف لا يعطّل التحليل: يُعلن عدم التوفر.
    """

    name = "jsonl_kb"

    def __init__(self, path: str | Path, top_k: int = 3) -> None:
        self._path = Path(path)
        self._top_k = max(1, top_k)

    def _load(self) -> list[dict]:
        records: list[dict] = []
        with self._path.open("r", encoding="utf-8") as handle:
            for line_no, line in enumerate(handle, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    logger.warning("kb_entry_skipped line=%s reason=invalid_json", line_no)
                    continue
                if not isinstance(record, dict) or not record.get("text"):
                    logger.warning("kb_entry_skipped line=%s reason=missing_text", line_no)
                    continue
                records.append(record)
        return records

    async def retrieve(self, query: RetrievalQuery) -> RetrievalOutcome:
        try:
            records = self._load()
        except OSError:
            logger.error("kb_read_failed path_present=true")
            return RetrievalOutcome(
                available=False,
                retriever=self.name,
                reason_code="rag_unreadable",
            )

        if not records:
            return RetrievalOutcome(
                available=False,
                retriever=self.name,
                reason_code="rag_empty",
            )

        terms = query.search_terms()
        scored: list[tuple[float, dict]] = []
        for record in records:
            haystack = " ".join(
                str(record.get(key) or "") for key in ("title", "text", "source")
            ) + " " + " ".join(str(tag) for tag in record.get("tags") or [])
            tokens = {
                token.lower()
                for token in _TOKEN_RE.findall(haystack)
                if token.lower() not in _STOPWORDS
            }
            if not tokens:
                continue
            overlap = len(tokens & terms)
            if overlap == 0:
                continue
            scored.append((overlap / len(terms), record))

        scored.sort(key=lambda item: item[0], reverse=True)
        passages = tuple(
            RetrievedPassage(
                id=str(record.get("id") or f"kb-{index}"),
                text=str(record["text"]),
                title=record.get("title"),
                source=record.get("source"),
                url=record.get("url"),
            )
            for index, (_, record) in enumerate(scored[: self._top_k])
        )
        return RetrievalOutcome(
            available=bool(passages),
            retriever=self.name,
            passages=passages,
            reason_code=None if passages else "rag_no_match",
        )


def build_retriever(settings: Settings) -> Retriever:
    """يربط محرك الاسترجاع إن توفّر ملف معرفة؛ وإلا يعلن عدم التهيئة صراحةً."""
    if settings.retrieval_kb_path and Path(settings.retrieval_kb_path).is_file():
        logger.info("retrieval_configured retriever=jsonl_kb")
        return JsonlKnowledgeBaseRetriever(settings.retrieval_kb_path, settings.retrieval_top_k)
    logger.info("retrieval_unconfigured")
    return UnconfiguredRetriever()
