import hashlib
import posixpath
import re
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from .config import AGENT_DOCUMENT_DIR, PROJECT_ROOT
from .markdown_parser import ParsedDocument, parse_markdown

_DOCUMENT_CODE_RE = re.compile(r"\b[A-Z][A-Z0-9]{1,9}_\d{2,4}\b")


@dataclass(frozen=True)
class StoredDocument:
    id: int
    source_name: str
    source_path: str
    source_kind: str
    status: str
    title: str | None
    content_hash: str


@dataclass(frozen=True)
class RelatedDocument:
    source_name: str
    source_path: str
    match_kind: str
    match_value: str
    label: str | None


class DraftDocumentStore:
    def __init__(
        self,
        database_path: Path | None = None,
        project_root: Path = PROJECT_ROOT,
    ) -> None:
        self.project_root = project_root.resolve()
        self.database_path = database_path or (
            AGENT_DOCUMENT_DIR / "data" / "scandocagent.sqlite3"
        )
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.upload_directory = (
            self.project_root / "agent-document" / "data" / "uploads"
        )
        self._initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY,
                    source_key TEXT NOT NULL UNIQUE,
                    source_name TEXT NOT NULL,
                    source_path TEXT NOT NULL,
                    source_kind TEXT NOT NULL
                        CHECK (source_kind IN ('repository', 'upload')),
                    status TEXT NOT NULL CHECK (status IN ('indexed', 'draft')),
                    title TEXT,
                    content_hash TEXT NOT NULL,
                    content TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_documents_content_hash
                    ON documents(content_hash);
                CREATE TABLE IF NOT EXISTS document_sections (
                    document_id INTEGER NOT NULL
                        REFERENCES documents(id) ON DELETE CASCADE,
                    ordinal INTEGER NOT NULL,
                    level INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    line_number INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    PRIMARY KEY (document_id, ordinal)
                );
                CREATE TABLE IF NOT EXISTS document_links (
                    source_document_id INTEGER NOT NULL
                        REFERENCES documents(id) ON DELETE CASCADE,
                    target_document_id INTEGER NOT NULL
                        REFERENCES documents(id) ON DELETE CASCADE,
                    match_kind TEXT NOT NULL
                        CHECK (match_kind IN ('markdown_link', 'shared_identifier')),
                    match_value TEXT NOT NULL,
                    label TEXT,
                    PRIMARY KEY (
                        source_document_id,
                        target_document_id,
                        match_kind,
                        match_value
                    )
                );
                """
            )

    def _upsert_document(
        self,
        connection: sqlite3.Connection,
        source_key: str,
        source_name: str,
        source_path: str,
        source_kind: str,
        status: str,
        document: ParsedDocument,
    ) -> int:
        content_hash = hashlib.sha256(document.content.encode("utf-8")).hexdigest()
        updated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        connection.execute(
            """
            INSERT INTO documents (
                source_key, source_name, source_path, source_kind, status,
                title, content_hash, content, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_key) DO UPDATE SET
                source_name = excluded.source_name,
                source_path = excluded.source_path,
                source_kind = excluded.source_kind,
                status = excluded.status,
                title = excluded.title,
                content_hash = excluded.content_hash,
                content = excluded.content,
                updated_at = excluded.updated_at
            """,
            (
                source_key,
                source_name,
                source_path,
                source_kind,
                status,
                document.title,
                content_hash,
                document.content,
                updated_at,
            ),
        )
        row = connection.execute(
            "SELECT id FROM documents WHERE source_key = ?",
            (source_key,),
        ).fetchone()
        if row is None:
            raise RuntimeError(f"Không lưu được tài liệu '{source_name}'.")
        document_id = int(row["id"])
        connection.execute(
            "DELETE FROM document_sections WHERE document_id = ?",
            (document_id,),
        )
        connection.executemany(
            """
            INSERT INTO document_sections (
                document_id, ordinal, level, title, line_number, content
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    document_id,
                    ordinal,
                    section.level,
                    section.title,
                    section.line_number,
                    section.content,
                )
                for ordinal, section in enumerate(document.sections)
            ],
        )
        return document_id

    def index_repository_documents(self) -> int:
        source_directories = (
            self.project_root / "input_document",
            self.project_root / "common_document",
            self.project_root / "common_docs",
            self.project_root / "docs",
            self.project_root / "agent-document" / "docs",
        )
        markdown_files = sorted(
            {
                file_path.resolve()
                for directory in source_directories
                if directory.is_dir()
                for file_path in directory.rglob("*")
                if file_path.is_file() and file_path.suffix.lower() == ".md"
            }
        )
        indexed_keys: set[str] = set()
        with self._connect() as connection:
            for file_path in markdown_files:
                relative_path = file_path.relative_to(self.project_root).as_posix()
                source_key = f"repository:{relative_path}"
                document = parse_markdown(
                    file_path.read_text(encoding="utf-8"),
                    source_name=file_path.name,
                )
                self._upsert_document(
                    connection,
                    source_key,
                    file_path.name,
                    relative_path,
                    "repository",
                    "indexed",
                    document,
                )
                indexed_keys.add(source_key)

            existing_keys = connection.execute(
                "SELECT id, source_key FROM documents WHERE source_kind = 'repository'"
            ).fetchall()
            stale_ids = [
                int(row["id"])
                for row in existing_keys
                if row["source_key"] not in indexed_keys
            ]
            connection.executemany(
                "DELETE FROM documents WHERE id = ?",
                [(document_id,) for document_id in stale_ids],
            )
        self._rebuild_links()
        return len(markdown_files)

    def save_upload(self, file_name: str, content: str) -> StoredDocument:
        safe_name = Path(file_name).name
        suffix = Path(safe_name).suffix.lower()
        if suffix not in {".md", ".txt"}:
            raise ValueError(
                f"File '{file_name}' chỉ hỗ trợ .md hoặc .txt."
            )
        document = parse_markdown(content, source_name=safe_name)
        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
        self.upload_directory.mkdir(parents=True, exist_ok=True)
        stored_file = self.upload_directory / (
            f"{Path(safe_name).stem}-{content_hash[:12]}{suffix}"
        )
        if not stored_file.exists():
            stored_file.write_text(content, encoding="utf-8")
        relative_path = stored_file.relative_to(self.project_root).as_posix()
        source_key = f"upload:{content_hash}"

        with self._connect() as connection:
            document_id = self._upsert_document(
                connection,
                source_key,
                safe_name,
                relative_path,
                "upload",
                "draft",
                document,
            )
        self._rebuild_links()
        return StoredDocument(
            id=document_id,
            source_name=safe_name,
            source_path=relative_path,
            source_kind="upload",
            status="draft",
            title=document.title,
            content_hash=content_hash,
        )

    def list_documents(self) -> tuple[StoredDocument, ...]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, source_name, source_path, source_kind, status,
                       title, content_hash
                FROM documents
                ORDER BY source_kind, source_name
                """
            ).fetchall()
        return tuple(
            StoredDocument(
                id=int(row["id"]),
                source_name=row["source_name"],
                source_path=row["source_path"],
                source_kind=row["source_kind"],
                status=row["status"],
                title=row["title"],
                content_hash=row["content_hash"],
            )
            for row in rows
        )

    def related_documents(self, document_id: int) -> tuple[RelatedDocument, ...]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT d.source_name, d.source_path, l.match_kind,
                       l.match_value, l.label
                FROM document_links AS l
                JOIN documents AS d
                  ON d.id = CASE
                      WHEN l.source_document_id = ? THEN l.target_document_id
                      ELSE l.source_document_id
                  END
                WHERE l.source_document_id = ? OR l.target_document_id = ?
                ORDER BY l.match_kind, d.source_name
                """,
                (document_id, document_id, document_id),
            ).fetchall()
        return tuple(
            RelatedDocument(
                source_name=row["source_name"],
                source_path=row["source_path"],
                match_kind=row["match_kind"],
                match_value=row["match_value"],
                label=row["label"],
            )
            for row in rows
        )

    def _rebuild_links(self) -> None:
        with self._connect() as connection:
            documents = connection.execute(
                """
                SELECT id, source_name, source_path, content
                FROM documents
                ORDER BY id
                """
            ).fetchall()
            connection.execute("DELETE FROM document_links")
            documents_by_path = {
                row["source_path"].casefold(): row for row in documents
            }
            documents_by_name: dict[str, list[sqlite3.Row]] = {}
            for row in documents:
                documents_by_name.setdefault(
                    row["source_name"].casefold(), []
                ).append(row)

            links: set[tuple[int, int, str, str, str | None]] = set()
            parsed_documents = {
                int(row["id"]): parse_markdown(
                    row["content"],
                    source_name=row["source_name"],
                )
                for row in documents
            }
            for row in documents:
                source_id = int(row["id"])
                parsed_document = parsed_documents[source_id]
                source_directory = posixpath.dirname(row["source_path"])
                for reference in parsed_document.references:
                    normalized_target = posixpath.normpath(
                        posixpath.join(source_directory, reference.target)
                    ).casefold()
                    targets = []
                    exact_target = documents_by_path.get(normalized_target)
                    if exact_target is not None:
                        targets = [exact_target]
                    else:
                        targets = documents_by_name.get(
                            Path(reference.target).name.casefold(), []
                        )
                    for target in targets:
                        target_id = int(target["id"])
                        if target_id != source_id:
                            links.add(
                                (
                                    source_id,
                                    target_id,
                                    "markdown_link",
                                    reference.target,
                                    reference.label,
                                )
                            )

                source_codes = set(_DOCUMENT_CODE_RE.findall(row["content"]))
                for target in documents:
                    target_id = int(target["id"])
                    if target_id == source_id:
                        continue
                    shared_codes = source_codes.intersection(
                        _DOCUMENT_CODE_RE.findall(target["content"])
                    )
                    for code in shared_codes:
                        links.add(
                            (
                                source_id,
                                target_id,
                                "shared_identifier",
                                code,
                                None,
                            )
                        )
            connection.executemany(
                """
                INSERT OR IGNORE INTO document_links (
                    source_document_id, target_document_id, match_kind,
                    match_value, label
                ) VALUES (?, ?, ?, ?, ?)
                """,
                sorted(
                    links,
                    key=lambda link: tuple(
                        "" if value is None else str(value) for value in link
                    ),
                ),
            )
