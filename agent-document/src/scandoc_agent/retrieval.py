import re
from collections import Counter
from math import log
import logging
from collections.abc import Mapping, Sequence
from pathlib import Path

from .chunking import section_paths, split_markdown_chunks
from .context_resolver import (
    CONVERSATION_LOG_LABEL,
    GENERATED_OUTPUT_LABEL,
    ResolvedReference,
)
from .markdown_parser import parse_markdown
from .vector_store_chroma import ChromaVectorStore, _classify_doc_kind

RAG_MODES = ("bm25", "embedding", "hybrid")
_LOGGER = logging.getLogger(__name__)
_METADATA_FILTER_FIELDS = {
    "source_name",
    "source_path",
    "section",
    "section_path",
    "doc_kind",
    "role",
}

_TOKEN_RE = re.compile(r"[^\W_]{2,}", re.UNICODE)
_HEADING_RE = re.compile(r"^(#{1,6})[ \t]+")
_STOPWORDS = {
    "các",
    "cho",
    "của",
    "được",
    "khi",
    "không",
    "là",
    "nào",
    "này",
    "như",
    "người",
    "trong",
    "với",
    "có",
    "đã",
    "đang",
    "sẽ",
    "đến",
    "những",
    "liên",
    "quan",
    "trước",
    "sau",
    "theo",
    "về",
    "tại",
    "gì",
    "sao",
    "thế",
    "hỏi",
    "biết",
    "tôi",
    "bạn",
    "hãy",
    "một",
    "vào",
    "ra",
    "lại",
    "thì",
    "mà",
    "bị",
}

_COMPOUND_SPLITS = (
    ("flow", "test"),
    ("test", "case"),
    ("chat", "log"),
    ("meeting", "note"),
    ("happy", "path"),
    ("use", "case"),
    ("work", "flow"),
    ("data", "base"),
    ("code", "base"),
)
_TYPO_MAP = {
    "conflick": "conflict",
    "conflicks": "conflict",
}


def _tokens(text: str) -> list[str]:
    raw_tokens = [token.casefold() for token in _TOKEN_RE.findall(text)]
    tokens: list[str] = []
    for token in raw_tokens:
        token = _TYPO_MAP.get(token, token)
        if token not in _STOPWORDS and len(token) >= 2:
            tokens.append(token)
        for prefix, suffix in _COMPOUND_SPLITS:
            if token.startswith(prefix) and token[len(prefix) :].startswith(suffix):
                if prefix not in _STOPWORDS and prefix not in tokens:
                    tokens.append(prefix)
                if suffix not in _STOPWORDS and suffix not in tokens:
                    tokens.append(suffix)
    return tokens


def _direct_section_content(
    section_content: str,
    section_level: int,
    is_conversation_log: bool = False,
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
        if (
            not is_conversation_log
            and heading
            and len(heading.group(1)) > section_level
        ):
            break
        lines.append(line)
    return "\n".join(lines)


def _filter_values(
    metadata_filters: Mapping[str, str | Sequence[str]] | None,
    field: str,
) -> set[str]:
    if not metadata_filters or field not in metadata_filters:
        return set()
    value = metadata_filters[field]
    values = [value] if isinstance(value, str) else value
    return {str(item).casefold() for item in values if str(item)}


def _reference_matches_filters(
    reference: ResolvedReference,
    metadata_filters: Mapping[str, str | Sequence[str]] | None,
) -> bool:
    for field in ("source_name", "source_path", "doc_kind"):
        expected = _filter_values(metadata_filters, field)
        if not expected:
            continue
        actual = (
            _classify_doc_kind(reference)
            if field == "doc_kind"
            else str(getattr(reference, field))
        )
        if actual.casefold() not in expected:
            return False

    role_filter = _filter_values(metadata_filters, "role")
    if role_filter:
        output_roles = {
            "pm_analysis.md": "pm",
            "ba_analysis.md": "ba",
            "dev_summary.md": "developer",
            "test_cases.md": "tester",
        }
        actual_role = (
            output_roles.get(reference.name.casefold(), "shared")
            if reference.label == GENERATED_OUTPUT_LABEL
            else "shared"
        )
        if actual_role not in role_filter and actual_role != "shared":
            return False
    return True


def _section_matches_filters(
    section_title: str,
    section_path: str,
    metadata_filters: Mapping[str, str | Sequence[str]] | None,
) -> bool:
    title_filter = _filter_values(metadata_filters, "section")
    if title_filter and section_title.casefold() not in title_filter:
        return False
    path_filter = _filter_values(metadata_filters, "section_path")
    if path_filter and section_path.casefold() not in path_filter:
        return False
    return True


def _generated_test_case_summary(
    references: tuple[ResolvedReference, ...],
) -> dict[str, str] | None:
    for reference in references:
        if (
            reference.label != GENERATED_OUTPUT_LABEL
            or reference.name.casefold() != "test_cases.md"
        ):
            continue

        document = parse_markdown(reference.content, reference.name)
        type_counts: Counter[str] = Counter()
        section_name = document.title or "Test cases"
        for table in document.tables:
            type_index = next(
                (
                    index
                    for index, header in enumerate(table.headers)
                    if header.strip().casefold() == "type"
                ),
                None,
            )
            if type_index is None:
                continue
            section_name = table.section or section_name
            for row in table.rows:
                if type_index < len(row) and row[type_index].strip():
                    type_counts[row[type_index].strip()] += 1

        if not type_counts:
            return None

        non_happy_path_types = {
            case_type: count
            for case_type, count in type_counts.items()
            if case_type.casefold() not in {"happy path", "happy", "positive"}
        }
        return {
            "source": reference.name,
            "section": section_name,
            "total_cases": str(sum(type_counts.values())),
            "counts_by_type": "; ".join(
                f"{case_type}: {type_counts[case_type]}"
                for case_type in sorted(type_counts, key=str.casefold)
            ),
            "non_happy_path_count": str(sum(non_happy_path_types.values())),
            "non_happy_path_types": ", ".join(
                sorted(non_happy_path_types, key=str.casefold)
            )
            or "Không có",
            "abnormal_type_count": str(
                sum(
                    count
                    for case_type, count in type_counts.items()
                    if case_type.casefold() == "abnormal"
                )
            ),
            "has_abnormal_type": str(
                any(
                    case_type.casefold() == "abnormal"
                    for case_type in type_counts
                )
            ),
        }
    return None


def _bm25_search_matches(
    query: str,
    references: tuple[ResolvedReference, ...],
    max_results: int = 5,
    metadata_filters: Mapping[str, str | Sequence[str]] | None = None,
) -> list[dict[str, str]]:
    query_tokens = set(_tokens(query))
    section_documents: list[tuple[str, str, str, str, list[str]]] = []

    if query_tokens:
        for reference in references:
            if not _reference_matches_filters(reference, metadata_filters):
                continue
            is_log = (
                reference.label == CONVERSATION_LOG_LABEL
                or reference.name.casefold().endswith("_chat_log.md")
            )
            document = parse_markdown(reference.content, reference.name)
            paths = section_paths(document.sections or ())
            log_context_tokens = (
                _tokens(reference.name)
                + ["chat", "log", "hội", "thoại", "trao", "đổi"]
                if is_log
                else []
            )
            for section, section_path in zip(document.sections or (), paths):
                direct_content = _direct_section_content(
                    section.content,
                    section.level,
                    is_conversation_log=is_log,
                )
                excerpt = direct_content.strip() or section.title
                if not _section_matches_filters(
                    section.title, section_path, metadata_filters
                ):
                    continue
                for chunk in split_markdown_chunks(excerpt):
                    section_tokens = (
                        _tokens(section.title) * 2
                        + _tokens(section_path)
                        + _tokens(chunk)
                        + log_context_tokens
                    )
                    if section_tokens:
                        section_documents.append(
                            (
                                reference.name,
                                section.title,
                                section_path,
                                chunk,
                                section_tokens,
                            )
                        )

            if is_log:
                turns = re.split(r"\n(?=## User)", reference.content)
                for turn in turns:
                    if not turn.strip().startswith("## User"):
                        continue
                    turn_lines = turn.strip().splitlines()
                    first_line = turn_lines[0] if turn_lines else "User"
                    user_q = turn_lines[2] if len(turn_lines) > 2 else first_line
                    turn_title = f"Lượt hỏi: {user_q[:60]}"
                    for turn_chunk in split_markdown_chunks(turn.strip()):
                        turn_tokens = (
                            _tokens(turn_title) * 2
                            + _tokens(turn_chunk)
                            + log_context_tokens
                        )
                        section_documents.append(
                            (
                                reference.name,
                                turn_title,
                                turn_title,
                                turn_chunk,
                                turn_tokens,
                            )
                        )

    matches: list[tuple[float, int, str, str, str, str]] = []
    if section_documents:
        document_count = len(section_documents)
        average_length = (
            sum(len(tokens) for _, _, _, _, tokens in section_documents)
            / document_count
        )
        document_frequencies: Counter[str] = Counter()
        for _, _, _, _, tokens in section_documents:
            document_frequencies.update(set(tokens))

        k1 = 1.5
        b = 0.75
        for source, section, section_path, excerpt, tokens in section_documents:
            term_frequencies = Counter(tokens)
            document_length = len(tokens)
            score = 0.0
            matched_terms = 0
            for token in sorted(query_tokens):
                term_frequency = term_frequencies[token]
                if not term_frequency:
                    continue
                matched_terms += 1
                inverse_document_frequency = log(
                    1
                    + (document_count - document_frequencies[token] + 0.5)
                    / (document_frequencies[token] + 0.5)
                )
                length_normalization = 1 - b + b * document_length / average_length
                score += (
                    inverse_document_frequency
                    * term_frequency
                    * (k1 + 1)
                    / (term_frequency + k1 * length_normalization)
                )
            if score > 0:
                matches.append(
                    (score, matched_terms, source, section, section_path, excerpt)
                )

    if matches:
        best_score = max(match[0] for match in matches)
        minimum_matched_terms = min(max(1, (len(query_tokens) + 1) // 2), 2)
        matches = [
            match
            for match in matches
            if match[1] >= minimum_matched_terms
            and match[0] >= best_score * 0.4
        ]
        matches.sort(
            key=lambda item: (-item[0], item[2].casefold(), item[3].casefold())
        )
    elif references and any(
        term in query.casefold()
        for term in (
            "phân tích",
            "tóm tắt",
            "tổng quan",
            "overview",
            "summary",
            "nói về",
            "giới thiệu",
            "yêu cầu",
            "mục đích",
            "chat log",
            "hội thoại",
            "trao đổi",
            "log",
        )
    ):
        primary_ref = next(
            (
                r
                for r in references
                if _reference_matches_filters(r, metadata_filters)
                and (
                    r.label == CONVERSATION_LOG_LABEL
                    or r.name.casefold().endswith("_chat_log.md")
                )
                and any(
                    k in query.casefold()
                    for k in ("chat log", "hội thoại", "trao đổi", "log")
                )
            ),
            None,
        ) or next(
            (
                r
                for r in references
                if _reference_matches_filters(r, metadata_filters)
                and r.label == "Tài liệu phân tích"
            ),
            None,
        )
        if primary_ref:
            is_primary_log = (
                primary_ref.label == CONVERSATION_LOG_LABEL
                or primary_ref.name.casefold().endswith("_chat_log.md")
            )
            doc = parse_markdown(primary_ref.content, primary_ref.name)
            paths = section_paths(doc.sections or ())
            for section, section_path in zip((doc.sections or ())[:2], paths[:2]):
                if not _section_matches_filters(
                    section.title, section_path, metadata_filters
                ):
                    continue
                direct = _direct_section_content(
                    section.content,
                    section.level,
                    is_conversation_log=is_primary_log,
                ).strip()
                matches.append(
                    (
                        1.0,
                        1,
                        primary_ref.name,
                        section.title,
                        section_path,
                        split_markdown_chunks(direct or section.title)[0],
                    )
                )

    return [
        {
            "source": name,
            "section": section,
            "section_path": section_path,
            "excerpt": excerpt,
            "score": f"{score:.6f}",
        }
        for score, _, name, section, section_path, excerpt in matches[:max_results]
    ]


def _embedding_search_matches(
    query: str,
    references: tuple[ResolvedReference, ...],
    max_results: int = 5,
    workspace_tag: str = "default",
    persist_directory=None,
    metadata_filters: Mapping[str, str | Sequence[str]] | None = None,
) -> list[dict[str, str]]:
    if not _tokens(query) or not references:
        return []
    store = ChromaVectorStore(persist_directory=persist_directory)
    role_filter = _filter_values(metadata_filters, "role")
    index_role = sorted(role_filter)[0] if role_filter else "shared"
    store.index_references(
        references,
        workspace_tag=workspace_tag,
        role=index_role,
    )
    return _search_indexed_embeddings(
        query,
        references,
        max_results=max_results,
        workspace_tag=workspace_tag,
        persist_directory=persist_directory,
        metadata_filters=metadata_filters,
    )


def _search_indexed_embeddings(
    query: str,
    references: tuple[ResolvedReference, ...],
    max_results: int,
    workspace_tag: str,
    persist_directory,
    metadata_filters: Mapping[str, str | Sequence[str]] | None,
) -> list[dict[str, str]]:
    store = ChromaVectorStore(persist_directory=persist_directory)
    role_filter = _filter_values(metadata_filters, "role")
    effective_filters = dict(metadata_filters or {})
    if role_filter:
        effective_filters["role"] = sorted(role_filter | {"shared"})
    allowed_sources = tuple(ref.name for ref in references)
    chroma_hits = store.search(
        query=query,
        workspace_tag=workspace_tag,
        allowed_sources=allowed_sources,
        metadata_filters=effective_filters,
        max_results=max_results,
    )
    return [
        {
            "source": hit["source"],
            "section": hit["section"],
            "section_path": hit.get("section_path", hit["section"]),
            "excerpt": hit["excerpt"],
            "chunk_id": hit.get("chunk_id", ""),
            "similarity": f"{hit.get('similarity', '')}",
        }
        for hit in chroma_hits
    ]


def _linked_references(
    matches: list[dict[str, str]],
    references: tuple[ResolvedReference, ...],
    metadata_filters: Mapping[str, str | Sequence[str]] | None,
) -> tuple[tuple[ResolvedReference, ...], dict[str, str]]:
    references_by_name: dict[str, list[ResolvedReference]] = {}
    for reference in references:
        references_by_name.setdefault(reference.name.casefold(), []).append(reference)

    linked_names: dict[str, str] = {}
    for match in matches:
        source_ref = next(
            (
                reference
                for reference in references_by_name.get(match["source"].casefold(), [])
                if _reference_matches_filters(reference, metadata_filters)
            ),
            None,
        )
        if source_ref is None:
            continue
        document = parse_markdown(source_ref.content, source_ref.name)
        for link in document.references:
            target_name = Path(link.target).name
            for target in references_by_name.get(target_name.casefold(), []):
                if (
                    target.source_path != source_ref.source_path
                    and _reference_matches_filters(target, metadata_filters)
                ):
                    linked_names.setdefault(target.source_path, source_ref.name)

    linked_refs = tuple(
        reference
        for reference in references
        if reference.source_path in linked_names
    )
    return linked_refs, linked_names


def _hybrid_rrf_matches(
    bm25_matches: list[dict[str, str]],
    embedding_matches: list[dict[str, str]],
    max_results: int = 5,
    rrf_k: int = 60,
) -> list[dict[str, str]]:
    """Hợp nhất kết quả BM25 + ChromaDB Embedding bằng Reciprocal Rank Fusion (RRF)."""
    scores: dict[tuple[str, str, str], float] = {}
    payloads: dict[tuple[str, str, str], dict[str, str]] = {}

    for rank, item in enumerate(bm25_matches, start=1):
        key = (
            item["source"].casefold(),
            item["section"].casefold(),
            item["excerpt"].casefold(),
        )
        scores[key] = scores.get(key, 0.0) + 1.0 / (rrf_k + rank)
        payloads.setdefault(key, item)

    for rank, item in enumerate(embedding_matches, start=1):
        key = (
            item["source"].casefold(),
            item["section"].casefold(),
            item["excerpt"].casefold(),
        )
        scores[key] = scores.get(key, 0.0) + 1.0 / (rrf_k + rank)
        payloads.setdefault(key, item)

    ranked_keys = sorted(
        scores,
        key=lambda k: (-scores[k], k[0], k[1], k[2]),
    )
    return [payloads[k] for k in ranked_keys[:max_results]]


def search_internal_documents(
    query: str,
    references: tuple[ResolvedReference, ...],
    max_results: int = 5,
    mode: str = "bm25",
    workspace_tag: str = "default",
    persist_directory=None,
    metadata_filters: Mapping[str, str | Sequence[str]] | None = None,
) -> dict[str, object]:
    normalized_mode = mode.strip().casefold()
    if normalized_mode not in RAG_MODES:
        raise ValueError(
            f"RAG mode không hợp lệ: {mode}. Chỉ hỗ trợ {', '.join(RAG_MODES)}."
        )
    unknown_filters = set(metadata_filters or {}) - _METADATA_FILTER_FIELDS
    if unknown_filters:
        raise ValueError(
            "Metadata filter không được hỗ trợ: "
            + ", ".join(sorted(unknown_filters))
        )
    for field, value in (metadata_filters or {}).items():
        if (isinstance(value, str) and not value.strip()) or (
            not isinstance(value, str) and not value
        ):
            raise ValueError(f"Metadata filter '{field}' không được để trống.")

    if normalized_mode == "bm25":
        final_matches = _bm25_search_matches(
            query,
            references,
            max_results=max_results,
            metadata_filters=metadata_filters,
        )
    elif normalized_mode == "embedding":
        final_matches = _embedding_search_matches(
            query,
            references,
            max_results=max_results,
            workspace_tag=workspace_tag,
            persist_directory=persist_directory,
            metadata_filters=metadata_filters,
        )
    else:
        candidate_limit = max(15, max_results * 3)
        bm25_hits = _bm25_search_matches(
            query,
            references,
            max_results=candidate_limit,
            metadata_filters=metadata_filters,
        )
        emb_hits = _embedding_search_matches(
            query,
            references,
            max_results=candidate_limit,
            workspace_tag=workspace_tag,
            persist_directory=persist_directory,
            metadata_filters=metadata_filters,
        )
        _LOGGER.debug(
            "RAG hybrid candidates query=%r filters=%s bm25_count=%d bm25_top=%s "
            "embedding_count=%d embedding_top=%s",
            query,
            dict(metadata_filters or {}),
            len(bm25_hits),
            [
                {
                    "source": hit["source"],
                    "section": hit["section"],
                    "score": hit.get("score"),
                }
                for hit in bm25_hits[:5]
            ],
            len(emb_hits),
            [
                {
                    "source": hit["source"],
                    "section": hit["section"],
                    "similarity": hit.get("similarity"),
                }
                for hit in emb_hits[:5]
            ],
        )
        final_matches = _hybrid_rrf_matches(
            bm25_hits,
            emb_hits,
            max_results=max_results,
        )

    result: dict[str, object] = {
        "matches": final_matches,
    }
    linked_refs, linked_from = _linked_references(
        final_matches,
        references,
        metadata_filters,
    )
    if linked_refs:
        if normalized_mode == "bm25":
            linked_hits = _bm25_search_matches(
                query,
                linked_refs,
                max_results=max(15, max_results * 3),
                metadata_filters=metadata_filters,
            )
        else:
            linked_embedding_hits = _search_indexed_embeddings(
                query,
                linked_refs,
                max_results=max(15, max_results * 3),
                workspace_tag=workspace_tag,
                persist_directory=persist_directory,
                metadata_filters=metadata_filters,
            )
            if normalized_mode == "hybrid":
                linked_bm25_hits = _bm25_search_matches(
                    query,
                    linked_refs,
                    max_results=max(15, max_results * 3),
                    metadata_filters=metadata_filters,
                )
                linked_hits = _hybrid_rrf_matches(
                    linked_bm25_hits,
                    linked_embedding_hits,
                    max_results=max(15, max_results * 3),
                )
            else:
                linked_hits = linked_embedding_hits

        for hit in linked_hits:
            hit["linked_from"] = linked_from.get(
                next(
                    (
                        reference.source_path
                        for reference in linked_refs
                        if reference.name.casefold() == hit["source"].casefold()
                    ),
                    "",
                ),
                "tài liệu liên kết",
            )
        if max_results > 1:
            existing_keys = {
                (hit["source"].casefold(), hit["section"].casefold(), hit["excerpt"].casefold())
                for hit in final_matches
            }
            unique_linked_hits = [
                hit
                for hit in linked_hits
                if (
                    hit["source"].casefold(),
                    hit["section"].casefold(),
                    hit["excerpt"].casefold(),
                )
                not in existing_keys
            ]
            expansion_slots = min(
                len(unique_linked_hits),
                max(1, max_results // 3),
            )
            final_matches = (
                final_matches[: max_results - expansion_slots]
                + unique_linked_hits[:expansion_slots]
            )
        result["matches"] = final_matches

    _LOGGER.debug(
        "RAG retrieval query=%r mode=%s filters=%s result_count=%d top_hits=%s",
        query,
        normalized_mode,
        dict(metadata_filters or {}),
        len(final_matches),
        [
            {
                "source": hit["source"],
                "section": hit["section"],
                "score": hit.get("score"),
                "similarity": hit.get("similarity"),
            }
            for hit in final_matches[:5]
        ],
    )
    result["matches"] = [
        {
            key: value
            for key, value in hit.items()
            if key not in {"score", "similarity", "chunk_id"}
        }
        for hit in final_matches
    ]
    if normalized_mode != "bm25":
        result["rag_mode"] = normalized_mode
    test_case_summary = _generated_test_case_summary(references)
    if test_case_summary is not None:
        result["test_case_summary"] = test_case_summary
    return result
