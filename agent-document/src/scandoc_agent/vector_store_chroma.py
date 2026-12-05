"""Persistent ChromaDB vector store with metadata filtering for ScanDocAgent."""

from __future__ import annotations

import hashlib
import logging
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from .config import AGENT_DOCUMENT_DIR
from .chunking import section_paths, split_markdown_chunks
from .context_resolver import (
    CONVERSATION_LOG_LABEL,
    GENERATED_OUTPUT_LABEL,
    ResolvedReference,
)
from .embeddings import (
    build_enriched_section_text,
    cosine_distance,
    embed_text,
    embed_texts,
)
from .markdown_parser import parse_markdown

try:
    import chromadb
except ImportError:  # pragma: no cover
    chromadb = None  # type: ignore[assignment]

COLLECTION_NAME = "scandoc_sections"
DEFAULT_CHROMA_DIR = AGENT_DOCUMENT_DIR / "data" / "chromadb"
_HEADING_RE = re.compile(r"^(#{1,6})[ \t]+")
_LOGGER = logging.getLogger(__name__)


def _classify_doc_kind(reference: ResolvedReference) -> str:
    if reference.label == GENERATED_OUTPUT_LABEL:
        return "output"
    if (
        reference.label == CONVERSATION_LOG_LABEL
        or reference.name.casefold().endswith("_chat_log.md")
    ):
        return "chat_log"
    if reference.label == "Tài liệu phân tích":
        return "dd"
    if "common" in reference.source_path.casefold():
        return "common"
    return "repo"


def _classify_role(reference: ResolvedReference) -> str:
    if _classify_doc_kind(reference) != "output":
        return "shared"
    output_roles = {
        "pm_analysis.md": "pm",
        "ba_analysis.md": "ba",
        "dev_summary.md": "developer",
        "test_cases.md": "tester",
    }
    return output_roles.get(reference.name.casefold(), "shared")


_MENTIONED_ID_RE = re.compile(
    r"\b(?:BR|AUTH|TC|API|ERR)[-_]?[A-Z0-9][A-Z0-9_-]*\b",
    re.IGNORECASE,
)
_MENTIONED_ENDPOINT_RE = re.compile(
    r"\b(?:GET|POST|PUT|PATCH|DELETE)\s+/[^\s`|]+",
    re.IGNORECASE,
)


def _mentioned_identifiers(text: str) -> str:
    identifiers = set(_MENTIONED_ID_RE.findall(text))
    identifiers.update(_MENTIONED_ENDPOINT_RE.findall(text))
    return ", ".join(sorted(identifiers, key=str.casefold))


def _extract_direct_excerpt(
    section_content: str,
    section_level: int,
    is_log: bool = False,
) -> str:
    lines: list[str] = []
    fence_marker: str | None = None
    for line in section_content.splitlines():
        stripped = line.lstrip()
        if fence_marker:
            if stripped.startswith(fence_marker):
                fence_marker = None
            lines.append(line)
            continue
        if stripped.startswith("```") or stripped.startswith("~~~"):
            fence_marker = stripped[:3]
            lines.append(line)
            continue
        heading = _HEADING_RE.match(line)
        if not is_log and heading and len(heading.group(1)) > section_level:
            break
        lines.append(line)
    return "\n".join(lines).strip()


class _FallbackVectorCollection:
    """Bộ sưu tập tương thích API ChromaDB khi môi trường chưa cài native chromadb."""

    def __init__(self, name: str) -> None:
        self.name = name
        self._store: dict[str, dict[str, Any]] = {}

    def count(self) -> int:
        return len(self._store)

    def upsert(
        self,
        ids: list[str],
        embeddings: list[list[float]],
        documents: list[str],
        metadatas: list[dict[str, Any]],
    ) -> None:
        for item_id, emb, doc, meta in zip(ids, embeddings, documents, metadatas):
            self._store[item_id] = {
                "id": item_id,
                "embedding": emb,
                "document": doc,
                "metadata": dict(meta),
            }

    def get(
        self,
        where: dict[str, Any] | None = None,
        include: list[str] | None = None,
    ) -> dict[str, list[Any]]:
        items = [
            item
            for item in self._store.values()
            if self._matches_where(item["metadata"], where)
        ]
        return {
            "ids": [item["id"] for item in items],
            "documents": [item["document"] for item in items],
            "metadatas": [item["metadata"] for item in items],
        }

    def delete(
        self,
        ids: list[str] | None = None,
        where: dict[str, Any] | None = None,
    ) -> None:
        selected = set(ids or ())
        for item_id, item in list(self._store.items()):
            if (not selected or item_id in selected) and self._matches_where(
                item["metadata"], where
            ):
                del self._store[item_id]

    @staticmethod
    def _matches_where(meta: dict[str, Any], where: dict[str, Any] | None) -> bool:
        if not where:
            return True
        if "$and" in where:
            return all(
                _FallbackVectorCollection._matches_where(meta, sub)
                for sub in where["$and"]
            )
        if "$or" in where:
            return any(
                _FallbackVectorCollection._matches_where(meta, sub)
                for sub in where["$or"]
            )
        for key, condition in where.items():
            actual = meta.get(key)
            if isinstance(condition, dict):
                if "$eq" in condition and actual != condition["$eq"]:
                    return False
                if "$ne" in condition and actual == condition["$ne"]:
                    return False
                if "$in" in condition and actual not in condition["$in"]:
                    return False
            elif actual != condition:
                return False
        return True

    def query(
        self,
        query_embeddings: list[list[float]],
        n_results: int = 5,
        where: dict[str, Any] | None = None,
        include: list[str] | None = None,
    ) -> dict[str, list[list[Any]]]:
        q_vec = np.asarray(query_embeddings[0], dtype=np.float64)
        candidates = [
            item
            for item in self._store.values()
            if self._matches_where(item["metadata"], where)
        ]
        scored = sorted(
            (
                (
                    cosine_distance(q_vec, item["embedding"]),
                    item,
                )
                for item in candidates
            ),
            key=lambda pair: pair[0],
        )[:n_results]
        return {
            "ids": [[item["id"] for _, item in scored]],
            "documents": [[item["document"] for _, item in scored]],
            "metadatas": [[item["metadata"] for _, item in scored]],
            "distances": [[float(dist) for dist, _ in scored]],
        }


_CLIENT_CACHE: dict[str, Any] = {}
_FALLBACK_COLLECTIONS: dict[str, _FallbackVectorCollection] = {}
_INDEXED_SIGNATURES: dict[str, str] = {}


class ChromaVectorStore:
    """Quản lý lập chỉ mục và truy vấn ngữ nghĩa trên ChromaDB PersistentClient."""

    def __init__(
        self,
        persist_directory: Path | None = None,
        collection_name: str = COLLECTION_NAME,
    ) -> None:
        self.persist_directory = (persist_directory or DEFAULT_CHROMA_DIR).resolve()
        self.collection_name = collection_name
        self.is_native_chromadb = False
        self._collection = self._init_collection()

    def _init_collection(self):
        key = f"{self.persist_directory}::{self.collection_name}"
        if chromadb is not None:
            try:
                self.persist_directory.mkdir(parents=True, exist_ok=True)
                client_key = str(self.persist_directory)
                if client_key not in _CLIENT_CACHE:
                    _CLIENT_CACHE[client_key] = chromadb.PersistentClient(
                        path=str(self.persist_directory)
                    )
                client = _CLIENT_CACHE[client_key]
                collection = client.get_or_create_collection(
                    name=self.collection_name,
                    metadata={"hnsw:space": "cosine"},
                )
                self.is_native_chromadb = True
                return collection
            except Exception:
                pass
        if key not in _FALLBACK_COLLECTIONS:
            _FALLBACK_COLLECTIONS[key] = _FallbackVectorCollection(self.collection_name)
        return _FALLBACK_COLLECTIONS[key]

    def count(self) -> int:
        return int(self._collection.count())

    def index_references(
        self,
        references: Sequence[ResolvedReference],
        workspace_tag: str = "default",
        role: str = "shared",
    ) -> int:
        """Trích xuất các section Markdown, tạo Enriched Embeddings theo batch và upsert vào ChromaDB."""
        ids: list[str] = []
        raw_documents: list[str] = []
        enriched_texts: list[str] = []
        metadatas: list[dict[str, Any]] = []

        signature_hasher = hashlib.sha256()
        for ref in references:
            signature_hasher.update(ref.label.encode("utf-8"))
            signature_hasher.update(ref.name.encode("utf-8"))
            signature_hasher.update(ref.source_path.encode("utf-8"))
            signature_hasher.update(
                hashlib.sha256(ref.content.encode("utf-8")).digest()
            )
        batch_signature = (
            f"{self.persist_directory}::{self.collection_name}::{workspace_tag}::{role}",
            signature_hasher.hexdigest(),
        )
        scope_key, signature = batch_signature
        if _INDEXED_SIGNATURES.get(scope_key) == signature and self.count() > 0:
            return self.count()

        for reference in references:
            if not reference.content.strip():
                continue
            doc_kind = _classify_doc_kind(reference)
            reference_role = _classify_role(reference)
            is_log = doc_kind == "chat_log"
            doc_hash = hashlib.sha256(
                f"{workspace_tag}:{role}:{reference.source_path}:{reference.content}".encode(
                    "utf-8"
                )
            ).hexdigest()[:12]

            parsed = parse_markdown(reference.content, reference.name)
            paths = section_paths(parsed.sections or ())
            linked_sources = sorted(
                {Path(link.target).name for link in parsed.references}
            )
            for ordinal, section in enumerate(parsed.sections or ()):
                excerpt = _extract_direct_excerpt(
                    section.content,
                    section.level,
                    is_log=is_log,
                )
                body = excerpt or section.title
                if not body.strip():
                    continue
                chunks = split_markdown_chunks(body)
                for chunk_index, chunk in enumerate(chunks):
                    chunk_id = f"{doc_hash}_sec_{ordinal}_{chunk_index}"
                    ids.append(chunk_id)
                    raw_documents.append(chunk)
                    enriched_texts.append(
                        build_enriched_section_text(
                            source_name=reference.name,
                            label=reference.label,
                            section_title=section.title,
                            section_path=paths[ordinal],
                            content=chunk,
                            role=reference_role,
                        )
                    )
                    metadatas.append(
                        {
                            "source_name": reference.name,
                            "source_path": reference.source_path,
                            "section": section.title,
                            "section_path": paths[ordinal],
                            "chunk_index": ordinal * 10000 + chunk_index,
                            "linked_sources": ", ".join(linked_sources),
                            "mentioned_ids": _mentioned_identifiers(chunk),
                            "doc_kind": doc_kind,
                            "role": reference_role,
                            "index_scope": role,
                            "workspace_tag": workspace_tag,
                        }
                    )

            if is_log:
                turns = re.split(r"\n(?=## User)", reference.content)
                for turn_idx, turn in enumerate(turns):
                    if not turn.strip().startswith("## User"):
                        continue
                    turn_lines = turn.strip().splitlines()
                    user_q = turn_lines[2] if len(turn_lines) > 2 else "User"
                    turn_title = f"Lượt hỏi: {user_q[:60]}"
                    for chunk_index, body in enumerate(split_markdown_chunks(turn.strip())):
                        chunk_id = f"{doc_hash}_turn_{turn_idx}_{chunk_index}"
                        ids.append(chunk_id)
                        raw_documents.append(body)
                        enriched_texts.append(
                            build_enriched_section_text(
                                source_name=reference.name,
                                label=reference.label,
                                section_title=turn_title,
                                section_path=turn_title,
                                content=body,
                                role=reference_role,
                            )
                        )
                        metadatas.append(
                            {
                                "source_name": reference.name,
                                "source_path": reference.source_path,
                                "section": turn_title,
                                "section_path": turn_title,
                                "chunk_index": 1_000_000 + turn_idx * 10000 + chunk_index,
                                "linked_sources": ", ".join(linked_sources),
                                "mentioned_ids": _mentioned_identifiers(body),
                                "doc_kind": "chat_log",
                                "role": reference_role,
                                "index_scope": role,
                                "workspace_tag": workspace_tag,
                            }
                        )

        if not ids:
            existing = self._collection.get(
                where={"workspace_tag": {"$eq": workspace_tag}},
                include=["metadatas"],
            )
            stale_ids = [
                item_id
                for item_id, metadata in zip(
                    existing.get("ids", []),
                    existing.get("metadatas", []),
                )
                if metadata.get("index_scope", metadata.get("role", "shared")) == role
            ]
            if stale_ids:
                self._collection.delete(ids=stale_ids)
            _INDEXED_SIGNATURES[scope_key] = signature
            return 0

        existing = self._collection.get(
            where={"workspace_tag": {"$eq": workspace_tag}},
            include=["metadatas"],
        )
        desired_ids = set(ids)
        existing_ids = existing.get("ids", [])
        existing_metadatas = existing.get("metadatas", [])
        stale_ids = []
        for item_id, metadata in zip(existing_ids, existing_metadatas):
            # Support indexes created before index_scope was added.
            item_scope = metadata.get("index_scope", metadata.get("role", "shared"))
            if item_scope == role and item_id not in desired_ids:
                stale_ids.append(item_id)
        if stale_ids:
            self._collection.delete(ids=stale_ids)

        embeddings = embed_texts(enriched_texts)
        self._collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=raw_documents,
            metadatas=metadatas,
        )
        _INDEXED_SIGNATURES[scope_key] = signature
        return len(ids)

    def search(
        self,
        query: str,
        workspace_tag: str = "default",
        allowed_sources: Sequence[str] | None = None,
        doc_kind: str | None = None,
        metadata_filters: dict[str, str | Sequence[str]] | None = None,
        max_results: int = 5,
        min_similarity: float = 0.16,
    ) -> list[dict[str, Any]]:
        """Truy vấn top-N section gần nghĩa nhất từ ChromaDB kết hợp bộ lọc metadata `where`."""
        if not query or not query.strip():
            return []
        total_items = self.count()
        if total_items == 0:
            return []

        clauses: list[dict[str, Any]] = [{"workspace_tag": {"$eq": workspace_tag}}]
        if doc_kind:
            clauses.append({"doc_kind": {"$eq": doc_kind}})
        if allowed_sources:
            unique_sources = sorted({name for name in allowed_sources if name})
            if len(unique_sources) == 1:
                clauses.append({"source_name": {"$eq": unique_sources[0]}})
            elif len(unique_sources) > 1:
                clauses.append({"source_name": {"$in": unique_sources}})
        allowed_metadata_fields = {
            "source_name",
            "source_path",
            "section",
            "section_path",
            "doc_kind",
            "role",
        }
        for field, value in (metadata_filters or {}).items():
            if field not in allowed_metadata_fields:
                raise ValueError(f"Metadata filter không được hỗ trợ: {field}")
            values = [value] if isinstance(value, str) else list(value)
            values = [item for item in values if item]
            if not values:
                return []
            clauses.append(
                {field: {"$eq": values[0]}}
                if len(values) == 1
                else {field: {"$in": values}}
            )

        where_filter: dict[str, Any] = (
            clauses[0] if len(clauses) == 1 else {"$and": clauses}
        )
        query_vec = embed_text(query)
        n_fetch = min(max(max_results * 2, 5), total_items)
        raw_result = self._collection.query(
            query_embeddings=[query_vec],
            n_results=n_fetch,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        docs = (raw_result.get("documents") or [[]])[0]
        metas = (raw_result.get("metadatas") or [[]])[0]
        dists = (raw_result.get("distances") or [[]])[0]

        matches: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        below_threshold = 0
        result_ids = (raw_result.get("ids") or [[]])[0]
        for item_id, doc, meta, dist in zip(result_ids, docs, metas, dists):
            similarity = round(1.0 - float(dist), 4)
            if similarity < min_similarity:
                below_threshold += 1
                continue
            source_name = str(meta.get("source_name", ""))
            section_name = str(meta.get("section", ""))
            dedup_key = str(item_id)
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)
            matches.append(
                {
                    "source": source_name,
                    "section": section_name,
                    "section_path": str(meta.get("section_path", section_name)),
                    "excerpt": str(doc),
                    "similarity": similarity,
                    "chunk_id": str(item_id),
                }
            )
        selected = matches[:max_results]
        _LOGGER.debug(
            "Chroma retrieval query=%r filters=%s fetched=%d below_similarity=%d "
            "passed_similarity=%d returned=%d truncated=%s",
            query,
            where_filter,
            len(docs),
            below_threshold,
            len(matches),
            len(selected),
            len(matches) > len(selected),
        )
        return selected
