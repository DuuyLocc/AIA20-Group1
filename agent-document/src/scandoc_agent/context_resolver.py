from dataclasses import dataclass
from pathlib import Path
from typing import Mapping
from urllib.parse import unquote

from .config import PROJECT_ROOT
from .markdown_parser import MarkdownReference

CONVERSATION_LOG_LABEL = "Bối cảnh hội thoại bổ sung"
GENERATED_OUTPUT_LABEL = "Bản phân tích được tạo"


@dataclass(frozen=True)
class ResolvedReference:
    label: str
    name: str
    content: str
    source_path: str


@dataclass(frozen=True)
class ContextResolution:
    references: tuple[ResolvedReference, ...]
    missing_targets: tuple[str, ...]


def load_repository_references(
    project_root: Path = PROJECT_ROOT,
) -> tuple[ResolvedReference, ...]:
    root = project_root.resolve()
    source_directories = (
        root / "input_document",
        root / "common_document",
        root / "common_docs",
        root / "docs",
    )
    references: list[ResolvedReference] = []
    seen_paths: set[str] = set()

    for directory in source_directories:
        if not directory.is_dir():
            continue
        resolved_directory = directory.resolve()
        for file_path in sorted(directory.rglob("*.md")):
            resolved_path = file_path.resolve()
            if not _is_within(resolved_path, (resolved_directory,)):
                continue
            identity = str(resolved_path)
            if identity in seen_paths:
                continue
            content = resolved_path.read_text(encoding="utf-8-sig")
            if not content.strip():
                raise ValueError(
                    f"Tài liệu repository '{resolved_path}' đang rỗng."
                )
            references.append(
                ResolvedReference(
                    label="Tài liệu repository",
                    name=resolved_path.name,
                    content=content,
                    source_path=resolved_path.relative_to(root).as_posix(),
                )
            )
            seen_paths.add(identity)

    if not references:
        raise FileNotFoundError(
            "Không tìm thấy tài liệu Markdown trong input_document/common_document."
        )
    return tuple(references)


def _is_within(path: Path, roots: tuple[Path, ...]) -> bool:
    for root in roots:
        try:
            path.relative_to(root)
            return True
        except ValueError:
            continue
    return False


def resolve_references(
    references: tuple[MarkdownReference, ...],
    source_path: Path | None = None,
    project_root: Path = PROJECT_ROOT,
    uploaded_documents: Mapping[str, str] | None = None,
) -> ContextResolution:
    root = project_root.resolve()
    allowed_roots = (
        (root / "common_document").resolve(),
        (root / "input_document").resolve(),
    )
    search_bases = (
        (source_path.resolve().parent,) if source_path else ()
    ) + (root / "input_document", root / "common_document")
    uploaded = {
        name.casefold(): content
        for name, content in (uploaded_documents or {}).items()
    }

    resolved: list[ResolvedReference] = []
    missing: list[str] = []
    seen_paths: set[str] = set()

    for reference in references:
        target = unquote(reference.target)
        target_path = Path(target)
        if target_path.is_absolute():
            missing.append(reference.target)
            continue

        uploaded_content = uploaded.get(target_path.name.casefold())
        if uploaded_content is not None:
            identity = f"uploaded:{target_path.name.casefold()}"
            if identity not in seen_paths:
                resolved.append(
                    ResolvedReference(
                        label=reference.label,
                        name=target_path.name,
                        content=uploaded_content,
                        source_path=identity,
                    )
                )
                seen_paths.add(identity)
            continue

        candidates = [
            (base / target_path).resolve()
            for base in search_bases
        ]
        candidates.extend(
            candidate
            for allowed_root in allowed_roots
            for candidate in allowed_root.glob(target_path.name)
        )

        matched_path = next(
            (
                candidate
                for candidate in candidates
                if _is_within(candidate, allowed_roots)
                and candidate.is_file()
                and candidate.suffix.lower() == ".md"
            ),
            None,
        )
        if matched_path is None:
            missing.append(reference.target)
            continue

        identity = str(matched_path)
        if identity in seen_paths:
            continue
        resolved.append(
            ResolvedReference(
                label=reference.label,
                name=matched_path.name,
                content=matched_path.read_text(encoding="utf-8"),
                source_path=matched_path.relative_to(root).as_posix(),
            )
        )
        seen_paths.add(identity)

    return ContextResolution(
        references=tuple(resolved),
        missing_targets=tuple(missing),
    )
