"""Streamlit web application for ScanDocAgent."""

from __future__ import annotations

from collections.abc import MutableMapping
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import html
from pathlib import Path
import time
from uuid import uuid4

import streamlit as st
from streamlit.runtime.scriptrunner_utils.script_run_context import get_script_run_ctx

from scandoc_agent.config import (
    AGENT_DOCUMENT_DIR,
    DEFAULT_MODEL,
    DEFAULT_MODELS_CONFIG,
    MODELS_CONFIG,
    format_authentication_error_message,
    format_unsupported_model_message,
    get_api_key,
    get_default_model,
    get_last_model_discovery_error,
    get_token_supported_models,
    is_model_supported_by_token,
    max_files_per_batch,
    sync_env_and_models,
)
from scandoc_agent.context_resolver import (
    CONVERSATION_LOG_LABEL,
    ContextResolution,
    ResolvedReference,
    load_repository_references,
)
from scandoc_agent.gemini_client import (
    MAX_CHAT_HISTORY_MESSAGES,
    ChatDecision,
    GeminiGenerator,
)
from scandoc_agent.markdown_parser import parse_markdown
from scandoc_agent.output import (
    OUTPUT_FILENAMES,
    normalize_markdown_output,
    render_chat_log,
)
from scandoc_agent.pipeline import analyze_document
from scandoc_agent.prompts import (
    CHAT_FALLBACK_PROMPT,
    build_role_instruction,
)
from scandoc_agent.providers import (
    DEFAULT_HF_LLM_MODEL,
    DEFAULT_OLLAMA_MODEL,
    PROVIDER_LABELS,
    detect_default_provider,
    inspect_ollama_service,
    inspect_provider_readiness,
)
from scandoc_agent.storage import DraftDocumentStore
from scandoc_agent.tts import synthesize_speech_to_wav
from scandoc_agent.ui_logging import (
    ProgressSnapshot,
    append_terminal_log,
    build_progress_snapshot,
    filter_tester_rows,
    parse_tester_table,
    render_progress_card_html,
    render_status_banner_html,
    render_terminal_html,
    validate_batch_preflight,
)
from scandoc_agent.ui_preferences import (
    DEFAULT_SHORTCUTS,
    THEME_PRESETS,
    build_custom_theme_css,
    build_keyboard_shortcuts_js,
    format_shortcut_display,
    normalize_shortcut_combo,
    resolve_chat_view_mode,
    t,
    validate_shortcut_pair,
)
from scandoc_agent.vector_store_chroma import ChromaVectorStore

ROLE_LABELS = {
    "pm": "PM",
    "ba": "BA",
    "developer": "Developer",
    "tester": "Tester",
}
RAG_MODE_LABELS = {
    "hybrid": "Hybrid (BM25 + ChromaDB Embedding)",
    "embedding": "Embedding Semantic (ChromaDB)",
    "bm25": "BM25 Lexical (Keyword Section)",
}
MAX_FILES_PER_BATCH = 3


def _ui_state() -> MutableMapping | None:
    """Return Streamlit session_state only when running inside a ScriptRunContext."""
    if get_script_run_ctx(suppress_warning=True) is None:
        return None
    return st.session_state


def _log_event(level: str, message: str) -> None:
    """Emit a console log line and mirror it into the Sidebar Terminal buffer."""
    print(f"[SCAN-DOC] [{level}] {message}", flush=True)
    state = _ui_state()
    if state is not None:
        logs = state.setdefault("terminal_logs", [])
        append_terminal_log(logs, level, message)


def _update_progress_state(
    completed_steps: int,
    total_steps: int,
    status_text: str,
    elapsed_seconds: float,
    state_kind: str,
) -> ProgressSnapshot:
    """Build and persist the current Process Progress Bar snapshot."""
    state = _ui_state()
    lang = state.get("ui_lang", "vi") if state is not None else "vi"
    snapshot = build_progress_snapshot(
        completed_steps=completed_steps,
        total_steps=total_steps,
        status_text=status_text,
        elapsed_seconds=elapsed_seconds,
        state_kind=state_kind,
        lang=lang,
    )
    if state is not None:
        state["last_progress_snapshot"] = snapshot
    return snapshot


def _set_app_error(
    title: str,
    message: str,
    *,
    kind: str = "error",
    source_hint: str | None = None,
) -> None:
    state = _ui_state()
    if state is not None:
        state["app_error_banner"] = {
            "title": title,
            "message": message,
            "kind": kind,
            "source_hint": source_hint,
        }


def _clear_app_error() -> None:
    state = _ui_state()
    if state is not None:
        state["app_error_banner"] = None


def _read_uploaded_file(uploaded_file) -> str:
    suffix = Path(uploaded_file.name).suffix.lower()
    if suffix not in {".md", ".txt"}:
        raise ValueError(f"File '{uploaded_file.name}' chỉ hỗ trợ .md hoặc .txt.")
    try:
        content = uploaded_file.getvalue().decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError(
            f"File '{uploaded_file.name}' không phải UTF-8 hợp lệ."
        ) from error
    if not content.strip():
        raise ValueError(f"File '{uploaded_file.name}' đang rỗng.")
    return content


def _load_conversation_log_references(uploaded_files) -> tuple[ResolvedReference, ...]:
    return tuple(
        ResolvedReference(
            label=CONVERSATION_LOG_LABEL,
            name=uploaded_file.name,
            content=_read_uploaded_file(uploaded_file),
            source_path=(
                f"uploaded_conversation_logs/{Path(uploaded_file.name).name}"
            ),
        )
        for uploaded_file in uploaded_files
    )


@st.cache_resource
def _get_document_store() -> DraftDocumentStore:
    return DraftDocumentStore()


@st.cache_resource
def _get_chroma_store() -> ChromaVectorStore:
    return ChromaVectorStore()


@st.cache_resource
def _get_chat_executor() -> ThreadPoolExecutor:
    return ThreadPoolExecutor(max_workers=4, thread_name_prefix="scandoc-chat")


def _chat_log_filename(workspace: dict, role: str) -> str:
    created_at = workspace.get("created_at")
    if created_at is None:
        created_at = datetime.now().strftime("%Y%m%d_%H%M%S")
        workspace["created_at"] = created_at
    source_stem = Path(workspace["source_name"]).stem
    return f"{source_stem}_{created_at}_{role}_chat_log.md"


def _max_files_for_roles(model_name: str, selected_roles: list[str]) -> int | None:
    if not selected_roles:
        return None
    return max_files_per_batch(
        model_name,
        len(selected_roles),
        MAX_FILES_PER_BATCH,
    )


def _save_workspaces(workspaces: dict[str, dict]) -> None:
    st.session_state["analysis_workspaces"] = workspaces


def _synthesize_tts_safe(text: str, *, online_mode: bool) -> dict[str, str]:
    """Synthesize speech audio cleanly without crashing chat completion."""
    try:
        tts_res = synthesize_speech_to_wav(text, allow_remote_model=online_mode)
        if tts_res.engine != "huggingface_vits":
            _log_event(
                "WARN",
                "[TTS-WARN] HuggingFace VITS unavailable -> fallback Local Waveform (.wav).",
            )
        return {"audio_path": str(tts_res.audio_path), "tts_engine": tts_res.engine}
    except Exception as tts_err:
        err_msg = str(tts_err)
        _log_event("WARN", f"[TTS-WARN] Không thể tạo audio: {err_msg}")
        return {"tts_error": err_msg}


def _answer_question_in_background(
    model_name: str,
    question: str,
    role: str,
    role_analysis: str,
    references: tuple[ResolvedReference, ...],
    history: tuple[tuple[str, str], ...],
    provider: str = "auto",
    online_mode: bool = True,
    rag_mode: str = "bm25",
    workspace_tag: str = "default",
    synthesize_tts: bool = False,
) -> ChatDecision | tuple[ChatDecision, dict[str, str] | None]:
    generator = GeminiGenerator(
        model_name=model_name,
        provider=provider,
        online_mode=online_mode,
        rag_mode=rag_mode,
        workspace_tag=workspace_tag,
    )
    decision = generator.answer_question(
        question=question,
        role=role,
        role_analysis=role_analysis,
        references=references,
        history=history,
    )
    if not synthesize_tts:
        return decision
    tts_meta = (
        _synthesize_tts_safe(decision.answer, online_mode=online_mode)
        if decision.answerable
        else None
    )
    return decision, tts_meta


def _research_question_in_background(
    model_name: str,
    question: str,
    provider: str = "auto",
    online_mode: bool = True,
) -> str:
    generator = GeminiGenerator(
        model_name=model_name,
        provider=provider,
        online_mode=online_mode,
    )
    return generator.research_question(question)


def _queue_chat_task(
    workspace_id: str,
    workspace: dict,
    role: str,
    task_kind: str,
    question: str,
    workspaces: dict[str, dict],
    history: tuple[tuple[str, str], ...] = (),
) -> None:
    executor = _get_chat_executor()
    provider = workspace.get("provider", "auto")
    online_mode = workspace.get("online_mode", True)
    rag_mode = workspace.get("rag_mode", "bm25")

    state = _ui_state()
    if state is not None and "enable-tts-toggle" in state:
        workspace["enable_tts"] = bool(state["enable-tts-toggle"])

    if task_kind == "answer":
        operation = _answer_question_in_background
        args = (
            workspace["model"],
            question,
            role,
            workspace["outputs"][role],
            workspace["references"],
            history,
            provider,
            online_mode,
            rag_mode,
            workspace_id,
            bool(workspace.get("enable_tts", False)),
        )
        description = (
            f"Đang đối chiếu câu hỏi ({RAG_MODE_LABELS.get(rag_mode, rag_mode)}) với "
            f"{workspace['source_name']} ({ROLE_LABELS[role]})"
        )
    elif task_kind == "research":
        operation = _research_question_in_background
        args = (workspace["model"], question, provider, online_mode)
        description = "Model đang tìm gợi ý theo yêu cầu của bạn"
    else:
        raise ValueError(f"Tác vụ chat không được hỗ trợ: {task_kind}")

    _log_event(
        "INFO",
        f"[CHAT-TASK] '{task_kind}' ({ROLE_LABELS.get(role, role)}): \"{question[:48]}\"",
    )

    try:
        future = executor.submit(operation, *args)
    except RuntimeError as error:
        workspace.setdefault("chat_errors", {})[role] = (
            f"Không thể bắt đầu tác vụ chat: {error}"
        )
        _log_event("ERROR", f"[CHAT-ERROR] Không thể bắt đầu tác vụ chat: {error}")
        workspaces[workspace_id] = workspace
        _save_workspaces(workspaces)
        return

    workspace.setdefault("chat_errors", {}).pop(role, None)
    workspace.setdefault("pending_chat_tasks", {})[role] = {
        "kind": task_kind,
        "question": question,
        "future": future,
        "started_at": time.monotonic(),
        "description": description,
    }
    workspaces[workspace_id] = workspace
    _save_workspaces(workspaces)


def _store_chat_decision(
    workspace: dict,
    role: str,
    question: str,
    decision: ChatDecision,
    *,
    precomputed_tts: dict[str, str] | None = None,
    skip_sync_tts: bool = False,
) -> None:
    if decision.answerable:
        answer = decision.answer
        if decision.sources:
            answer += "\n\n**Nguồn:** " + ", ".join(
                f"`{source}`" for source in decision.sources
            )
        assistant_message = answer
    else:
        assistant_message = CHAT_FALLBACK_PROMPT
        workspace["pending_research"][role] = question

    asst_entry: dict = {"role": "assistant", "content": assistant_message}
    if decision.prompt_tokens > 0 or decision.candidates_tokens > 0:
        asst_entry["prompt_tokens"] = decision.prompt_tokens
        asst_entry["candidates_tokens"] = decision.candidates_tokens
        asst_entry["total_tokens"] = decision.total_tokens

    tts_meta = precomputed_tts
    if (
        tts_meta is None
        and not skip_sync_tts
        and decision.answerable
        and workspace.get("enable_tts", False)
    ):
        tts_meta = _synthesize_tts_safe(
            decision.answer,
            online_mode=workspace.get("online_mode", True),
        )

    if tts_meta:
        if "audio_path" in tts_meta:
            asst_entry["audio_path"] = tts_meta["audio_path"]
            asst_entry["tts_engine"] = tts_meta.get("tts_engine", "local_waveform_fallback")
        if "tts_error" in tts_meta:
            asst_entry["tts_error"] = tts_meta["tts_error"]

    history = workspace["chat_histories"].setdefault(role, [])
    history.extend(
        [
            {"role": "user", "content": question},
            asst_entry,
        ]
    )


@st.fragment(run_every=1)
def _render_pending_chat_task(workspace_id: str, role: str) -> None:
    workspaces = st.session_state.get("analysis_workspaces", {})
    workspace = workspaces.get(workspace_id)
    if workspace is None:
        return

    pending_tasks = workspace.setdefault("pending_chat_tasks", {})
    task = pending_tasks.get(role)
    if task is None:
        return

    future = task["future"]
    if not future.done():
        elapsed_seconds = max(0, int(time.monotonic() - task["started_at"]))
        st.caption(f"⏳ {task['description']} · {elapsed_seconds}s")
        return

    try:
        result = future.result()
        if task["kind"] == "answer":
            if isinstance(result, tuple):
                decision_obj, precomputed_tts = result
            else:
                decision_obj, precomputed_tts = result, None
            _store_chat_decision(
                workspace,
                role,
                task["question"],
                decision_obj,
                precomputed_tts=precomputed_tts,
                skip_sync_tts=True,
            )
            _log_event("DONE", f"[CHAT-DONE] Completed answer for {ROLE_LABELS.get(role, role)}.")
        else:
            history = workspace["chat_histories"].setdefault(role, [])
            history.extend(
                [
                    {
                        "role": "user",
                        "content": "Có, hãy tìm gợi ý cho câu hỏi trước đó.",
                    },
                    {
                        "role": "assistant",
                        "source_kind": "research",
                        "content": (
                            "**Gợi ý từ Gemini (chưa được xác nhận bởi tài liệu "
                            "repository):**\n\n"
                            f"{result}\n\n"
                            "_Gợi ý này dựa trên kiến thức tổng quát của model, "
                            "không phải kết quả tìm kiếm web._"
                        ),
                    },
                ]
            )
            workspace["pending_research"].pop(role, None)
            _log_event("DONE", "[RESEARCH] Returned model suggestion.")
    except Exception as error:
        operation_name = (
            "Không thể trả lời câu hỏi"
            if task["kind"] == "answer"
            else "Không thể lấy gợi ý từ Gemini"
        )
        err_text = f"{operation_name}: {error}"
        workspace.setdefault("chat_errors", {})[role] = err_text
        _log_event("ERROR", f"[CHAT-ERROR] {err_text}")

    pending_tasks.pop(role, None)
    workspaces[workspace_id] = workspace
    _save_workspaces(workspaces)
    st.rerun()


def _render_chat_body(
    workspace_id: str,
    role: str,
    lang: str,
    chat_view_mode: str = "compact",
) -> None:
    """Render scrollable chat history, TTS controls, error banners, and input form."""
    workspaces = st.session_state.get("analysis_workspaces", {})
    workspace = workspaces.get(workspace_id)
    if workspace is None:
        return

    history = workspace["chat_histories"].setdefault(role, [])
    auto_tts_enabled = bool(
        st.session_state.get("enable-tts-toggle", workspace.get("enable_tts", True))
    )

    if len(history) > MAX_CHAT_HISTORY_MESSAGES:
        st.caption(t(lang, "chat_history_cap"))

    feed_height = 500 if chat_view_mode in {"half", "full"} else 245
    with st.container(height=feed_height, border=False, key="floating-chat-feed"):
        if not history:
            st.caption(t(lang, "chat_empty"))
        for msg_idx, message in enumerate(history):
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
                if message.get("role") == "assistant" and "prompt_tokens" in message:
                    st.caption(
                        f"⚡ **Input:** {message['prompt_tokens']:,} | "
                        f"**Output:** {message.get('candidates_tokens', 0):,} | "
                        f"**Tổng:** {message.get('total_tokens', 0):,} | "
                        f"**RAG:** `{workspace.get('rag_mode', 'bm25')}`"
                    )
                if message.get("role") == "assistant" and not message["content"].startswith(
                    "Hiện tại tôi chưa có thông tin"
                ):
                    audio_path_str = message.get("audio_path")
                    if audio_path_str and Path(audio_path_str).is_file():
                        engine = message.get("tts_engine")
                        if engine == "huggingface_vits":
                            st.caption("🔊 **Voice Output:** HuggingFace VITS (`facebook/mms-tts-vie`)")
                        else:
                            st.caption("⚠️ **Voice Output:** Local Waveform Fallback (`.wav`)")
                        st.audio(Path(audio_path_str).read_bytes(), format="audio/wav")
                    elif not auto_tts_enabled or message.get("tts_error"):
                        if message.get("tts_error"):
                            st.caption(f"⚠️ TTS: {message['tts_error']}")
                        if st.button(
                            t(lang, "tts_play_btn"),
                            key=f"tts-btn-{workspace_id}-{role}-{msg_idx}",
                        ):
                            try:
                                tts_res = synthesize_speech_to_wav(
                                    message["content"],
                                    allow_remote_model=workspace.get("online_mode", True),
                                )
                                message["audio_path"] = str(tts_res.audio_path)
                                message["tts_engine"] = tts_res.engine
                                message.pop("tts_error", None)
                                _log_event(
                                    "INFO",
                                    f"[TTS] Synthesized response #{msg_idx + 1} ({tts_res.engine}).",
                                )
                                _save_workspaces(workspaces)
                                st.rerun()
                            except Exception as tts_error:
                                warn_msg = f"Không tạo được file âm thanh TTS: {tts_error}"
                                _log_event("WARN", f"[TTS-WARN] {warn_msg}")
                                st.warning(warn_msg)

    chat_errors = workspace.setdefault("chat_errors", {})
    if chat_errors.get(role):
        st.markdown(
            render_status_banner_html(
                "Chat Error",
                chat_errors[role],
                kind="error",
                source_hint="chat_errors",
            ),
            unsafe_allow_html=True,
        )

    pending_tasks = workspace.setdefault("pending_chat_tasks", {})
    pending_task = pending_tasks.get(role)
    pending_question = workspace["pending_research"].get(role)
    if pending_question and pending_task is None:
        st.info(t(lang, "research_prompt"))
        yes_col, no_col = st.columns(2)
        if yes_col.button(
            t(lang, "research_yes"),
            key=f"research-yes-{workspace_id}-{role}",
            type="primary",
            width="stretch",
        ):
            _queue_chat_task(
                workspace_id, workspace, role, "research", pending_question, workspaces
            )
            st.rerun()
        if no_col.button(
            t(lang, "research_no"),
            key=f"research-no-{workspace_id}-{role}",
            width="stretch",
        ):
            chat_errors.pop(role, None)
            history.extend(
                [
                    {"role": "user", "content": "Không, cảm ơn."},
                    {
                        "role": "assistant",
                        "content": (
                            "Được. Tôi sẽ chỉ trả lời dựa trên bản phân tích và "
                            "tài liệu repository hiện có."
                        ),
                    },
                ]
            )
            workspace["pending_research"].pop(role, None)
            workspaces[workspace_id] = workspace
            _save_workspaces(workspaces)
            st.rerun()

    focus_disp = format_shortcut_display(
        st.session_state.get("shortcuts", DEFAULT_SHORTCUTS)["focus_chat"]
    )
    with st.form(
        key=f"chat-form-{workspace_id}-{role}",
        clear_on_submit=True,
    ):
        input_col, submit_col = st.columns([5, 1])
        with input_col:
            question = st.text_input(
                "Chat Question",
                key=f"chat-input-{workspace_id}-{role}",
                placeholder=t(lang, "chat_placeholder", shortcut=focus_disp),
                label_visibility="collapsed",
            )
        with submit_col:
            submitted = st.form_submit_button(
                t(lang, "send_btn"),
                disabled=pending_task is not None,
                type="primary",
                width="stretch",
            )

    if pending_task is not None:
        _render_pending_chat_task(workspace_id, role)
        return
    if not submitted:
        return
    if not question.strip():
        st.warning("Hãy nhập câu hỏi trước khi gửi.")
        _log_event("WARN", "[CHAT-VAL] Hãy nhập câu hỏi trước khi gửi.")
        return

    previous_history = [
        (message["role"], message["content"])
        for message in history
        if message.get("source_kind") != "research"
    ]
    _queue_chat_task(
        workspace_id,
        workspace,
        role,
        "answer",
        question.strip(),
        workspaces,
        tuple(previous_history),
    )
    st.rerun()


class _RepoSampleFile:
    """Adapter giả lập UploadedFile cho tài liệu mẫu chọn nhanh từ input_document/."""

    def __init__(self, path: Path) -> None:
        self.name = path.name
        self._bytes = path.read_bytes()

    def getvalue(self) -> bytes:
        return self._bytes


def _run_analysis_batch(
    uploaded_files,
    conversation_log_files,
    roles: list[str],
    model_name: str,
    store: DraftDocumentStore,
    workspaces: dict[str, dict],
    provider: str = "auto",
    online_mode: bool = True,
    rag_mode: str = "bm25",
    enable_tts: bool = False,
    progress_slot=None,
) -> None:
    started_at = time.monotonic()
    _clear_app_error()
    _log_event(
        "INFO",
        f"[BATCH] Phân tích {len(uploaded_files)} file x {len(roles)} role "
        f"({', '.join(ROLE_LABELS.get(r, r) for r in roles)}) bằng '{model_name}'",
    )

    try:
        references = (
            load_repository_references()
            + _load_conversation_log_references(conversation_log_files or [])
        )
    except (FileNotFoundError, OSError, ValueError) as error:
        err_msg = f"Không thể đọc tài liệu nguồn hoặc conversation log: {error}"
        _log_event("ERROR", err_msg)
        _set_app_error("Lỗi đọc tài liệu", err_msg, source_hint="load_repository_references")
        _update_progress_state(0, 1, err_msg, time.monotonic() - started_at, "error")
        st.error(err_msg)
        return

    context = ContextResolution(references=references, missing_targets=())
    try:
        generator = GeminiGenerator(
            model_name=model_name,
            provider=provider,
            online_mode=online_mode,
            rag_mode=rag_mode,
        )
    except Exception as error:
        err_msg = f"Không thể khởi tạo LLM Provider: {error}"
        _log_event("ERROR", err_msg)
        _set_app_error("Lỗi khởi tạo Provider", err_msg, source_hint="GeminiGenerator")
        _update_progress_state(0, 1, err_msg, time.monotonic() - started_at, "error")
        st.error(err_msg)
        return

    progress = st.progress(0, text="Đang chuẩn bị phân tích...")
    total_steps = len(uploaded_files) * len(roles)
    completed_steps = 0
    latest_ws_id: str | None = None
    batch_error_count = 0

    snap = _update_progress_state(
        0, total_steps, "Đang chuẩn bị phân tích...", 0.0, "running"
    )
    if progress_slot is not None:
        progress_slot.markdown(render_progress_card_html(snap), unsafe_allow_html=True)

    for uploaded_file in uploaded_files:
        try:
            _log_event("INFO", f"[FILE] Đọc & parse Markdown: {uploaded_file.name}")
            content = _read_uploaded_file(uploaded_file)
            document = parse_markdown(content, source_name=uploaded_file.name)
            saved_document = store.save_upload(uploaded_file.name, content)
        except (OSError, UnicodeDecodeError, ValueError) as error:
            batch_error_count += 1
            err_msg = f"Không thể xử lý '{uploaded_file.name}': {error}"
            _log_event("ERROR", err_msg)
            _set_app_error("Lỗi xử lý file", err_msg, source_hint="_read_uploaded_file")
            st.error(err_msg)
            completed_steps += len(roles)
            progress.progress(
                min(completed_steps / max(total_steps, 1), 1.0),
                text=f"Đã bỏ qua {uploaded_file.name}",
            )
            snap = _update_progress_state(
                completed_steps,
                total_steps,
                f"Đã bỏ qua {uploaded_file.name}",
                time.monotonic() - started_at,
                "error",
            )
            if progress_slot is not None:
                progress_slot.markdown(render_progress_card_html(snap), unsafe_allow_html=True)
            continue

        workspace_id = uuid4().hex
        uploaded_reference = ResolvedReference(
            label="Tài liệu phân tích",
            name=uploaded_file.name,
            content=content,
            source_path=saved_document.source_path,
        )
        ws_references = (uploaded_reference, *references)
        chroma_chunks = 0
        if rag_mode in {"embedding", "hybrid"}:
            try:
                chroma_store = _get_chroma_store()
                chroma_chunks = chroma_store.index_references(
                    ws_references,
                    workspace_tag=workspace_id,
                )
            except Exception as chroma_err:
                _log_event("WARN", f"[CHROMA-WARN] {chroma_err}")

        workspace = {
            "source_name": uploaded_file.name,
            "created_at": datetime.now().strftime("%Y%m%d_%H%M%S"),
            "source_path": saved_document.source_path,
            "model": model_name,
            "provider": provider,
            "online_mode": online_mode,
            "rag_mode": rag_mode,
            "enable_tts": enable_tts,
            "chroma_chunks": chroma_chunks,
            "outputs": {},
            "output_audios": {},
            "errors": {},
            "token_usage": {},
            "references": ws_references,
            "chat_histories": {},
            "pending_research": {},
            "pending_chat_tasks": {},
            "chat_errors": {},
        }
        workspaces[workspace_id] = workspace

        for role in roles:
            step_label = f"{uploaded_file.name}: {ROLE_LABELS[role]}"
            try:
                _log_event("INFO", f"[ANALYZE] Đang phân tích {step_label}...")
                with st.spinner(
                    f"Đang đối chiếu {uploaded_file.name} với tài liệu nguồn "
                    f"theo góc nhìn {ROLE_LABELS[role]}...",
                    show_time=True,
                ):
                    role_output = analyze_document(
                        document,
                        context,
                        [role],
                        generator,
                    )[role]
                workspace["outputs"][role] = role_output
                if hasattr(generator, "last_token_usage") and generator.last_token_usage:
                    usage = dict(generator.last_token_usage)
                    workspace["token_usage"][role] = usage
                    out_tok = usage.get("candidates_tokens", usage.get("candidates_token", 0))
                    _log_event(
                        "DONE",
                        f"[ANALYZE-DONE] {step_label} | Tokens: "
                        f"In={usage.get('prompt_tokens', 0):,}, Out={out_tok:,}, "
                        f"Total={usage.get('total_tokens', 0):,}",
                    )
                else:
                    _log_event("DONE", f"[ANALYZE-DONE] {step_label}")
            except Exception as error:
                workspace["errors"][role] = str(error)
                batch_error_count += 1
                _log_event("ERROR", f"[ANALYZE-ERROR] {step_label}: {error}")

            completed_steps += 1
            progress.progress(
                min(completed_steps / max(total_steps, 1), 1.0),
                text=step_label,
            )
            snap = _update_progress_state(
                completed_steps,
                total_steps,
                step_label,
                time.monotonic() - started_at,
                "running",
            )
            if progress_slot is not None:
                progress_slot.markdown(render_progress_card_html(snap), unsafe_allow_html=True)

        if workspace["outputs"] or workspace["errors"]:
            workspaces[workspace_id] = workspace
            latest_ws_id = workspace_id
        else:
            workspaces.pop(workspace_id, None)

        if not workspace["outputs"]:
            unique_errors = list(dict.fromkeys(workspace["errors"].values()))
            for err_msg in unique_errors:
                full_err = f"Không thể phân tích `{uploaded_file.name}`: {err_msg}"
                _set_app_error("Phân tích thất bại", full_err, source_hint=uploaded_file.name)
                st.error(full_err)

    progress.empty()
    _save_workspaces(workspaces)
    state = _ui_state()
    if state is not None and latest_ws_id is not None:
        state["active_workspace_id"] = latest_ws_id
        latest_ws = workspaces.get(latest_ws_id, {})
        avail = [r for r in ROLE_LABELS if r in latest_ws.get("outputs", {})]
        if avail:
            state["active_role"] = avail[-1]
        elif latest_ws.get("errors"):
            state["active_role"] = next(iter(latest_ws["errors"]))

    final_kind = "error" if batch_error_count > 0 else "success"
    final_text = (
        f"Hoàn tất {completed_steps}/{total_steps} bước"
        if batch_error_count == 0
        else f"Hoàn tất {completed_steps}/{total_steps} bước ({batch_error_count} lỗi)"
    )
    _update_progress_state(
        completed_steps,
        max(total_steps, 1),
        final_text,
        time.monotonic() - started_at,
        final_kind,
    )


def _init_ui_session_state() -> None:
    """Initialize all persistent UI preferences and workspace state keys."""
    defaults: dict[str, object] = {
        "ui_lang": "vi",
        "theme_mode": "system",
        "custom_bg": "",
        "custom_text": "",
        "sidebar_visible": True,
        "terminal_visible": True,
        "terminal_logs": [],
        "chat_open": True,
        "chat_view_mode": "compact",
        "chat_full_view": False,
        "output_full_view": False,
        "shortcuts": dict(DEFAULT_SHORTCUTS),
        "shortcut_validation_err": None,
        "confirm_clear_all": False,
        "confirm_clear_chat": False,
        "show_prompt_modal": False,
        "active_workspace_id": None,
        "active_role": "tester",
        "tester_type_filter": "ALL",
        "app_error_banner": None,
        "library_error_banner": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val

    if "last_progress_snapshot" not in st.session_state:
        st.session_state["last_progress_snapshot"] = build_progress_snapshot(
            0, 0, "Sẵn sàng phân tích tài liệu", 0.0, state_kind="idle",
            lang=st.session_state["ui_lang"],
        )


def _get_chat_view_mode() -> str:
    """Resolve current chat panel mode while honoring legacy ``chat_full_view``."""
    return resolve_chat_view_mode(
        str(st.session_state.get("chat_view_mode", "compact") or "compact"),
        chat_full_view=bool(st.session_state.get("chat_full_view", False)),
    )


def _set_chat_view_mode(target_mode: str) -> None:
    """Persist chat panel mode (compact | half | full) and keep boolean flag synced."""
    normalized = resolve_chat_view_mode(target_mode)
    st.session_state["chat_view_mode"] = normalized
    st.session_state["chat_full_view"] = normalized == "full"


def _compute_token_totals(workspaces: dict[str, dict]) -> tuple[int, int, int]:
    prompt_total = 0
    output_total = 0
    combined_total = 0
    for ws in workspaces.values():
        for usage in ws.get("token_usage", {}).values():
            prompt_total += usage.get("prompt_tokens", 0)
            output_total += usage.get("candidates_tokens", usage.get("candidates_token", 0))
            combined_total += usage.get("total_tokens", 0)
        for chat_list in ws.get("chat_histories", {}).values():
            for msg in chat_list:
                if "prompt_tokens" in msg:
                    prompt_total += msg.get("prompt_tokens", 0)
                    output_total += msg.get("candidates_tokens", 0)
                    combined_total += msg.get("total_tokens", 0)
    return prompt_total, output_total, combined_total


@st.dialog("System Prompt", width="large")
def _open_system_prompt_dialog(selected_roles: list[str], lang: str = "vi") -> None:
    st.markdown(f"### {t(lang, 'system_prompt_btn')}")
    roles_to_show = selected_roles or list(ROLE_LABELS)
    for role in roles_to_show:
        st.markdown(f"**{ROLE_LABELS.get(role, role)}**")
        st.code(build_role_instruction(role), language="text")


def _render_top_header(lang: str) -> None:
    """Render the app title, ? Guide popover, and Settings popover."""
    col_title, col_help, col_settings = st.columns(
        [7.6, 1.3, 1.4], vertical_alignment="top"
    )
    with col_title:
        st.title(t(lang, "app_title"))
        st.caption(t(lang, "app_subtitle"))

    shortcuts = st.session_state.get("shortcuts", DEFAULT_SHORTCUTS)
    toggle_disp = format_shortcut_display(shortcuts["toggle_chat"])
    focus_disp = format_shortcut_display(shortcuts["focus_chat"])

    with col_help:
        with st.popover(f"❓ {t(lang, 'help_btn')}", width="stretch"):
            st.subheader(t(lang, "help_title"))
            for step_idx in range(1, 5):
                st.markdown(f"{step_idx}. {t(lang, f'help_step_{step_idx}')}")
            st.divider()
            st.markdown(f"**{t(lang, 'help_shortcuts_title')}**")
            st.caption(f"• `{toggle_disp}` — {t(lang, 'shortcut_toggle_label')}")
            st.caption(f"• `{focus_disp}` — {t(lang, 'shortcut_focus_label')}")

    with col_settings:
        with st.popover(f"⚙️ {t(lang, 'settings_btn')}", width="stretch"):
            st.subheader(t(lang, "settings_title"))

            lang_options = ["vi", "en"]
            chosen_lang = st.segmented_control(
                t(lang, "language_label"),
                options=lang_options,
                default=lang,
                format_func=lambda code: t(lang, f"lang_{code}"),
                key="settings-lang-control",
            )
            if chosen_lang is None:
                st.session_state["settings-lang-control"] = lang
                st.rerun()
            if chosen_lang != lang:
                st.session_state["ui_lang"] = chosen_lang
                st.rerun()

            theme_options = ["system", "light", "dark"]
            current_theme = st.session_state.get("theme_mode", "system")
            chosen_theme = st.segmented_control(
                t(lang, "theme_mode_label"),
                options=theme_options,
                default=current_theme,
                format_func=lambda m: t(lang, f"theme_{m}"),
                key="settings-theme-control",
            )
            if chosen_theme is None:
                st.session_state["settings-theme-control"] = current_theme
                st.rerun()
            if chosen_theme != current_theme:
                st.session_state["theme_mode"] = chosen_theme
                st.session_state["custom_bg"] = ""
                st.session_state["custom_text"] = ""
                st.session_state.pop("settings-bg-picker", None)
                st.session_state.pop("settings-text-picker", None)
                st.rerun()

            preset = THEME_PRESETS.get(current_theme, THEME_PRESETS["system"])
            bg_col, text_col = st.columns(2)
            with bg_col:
                picked_bg = st.color_picker(
                    t(lang, "custom_bg_label"),
                    value=st.session_state.get("custom_bg") or preset["bg"],
                    key="settings-bg-picker",
                )
            with text_col:
                picked_text = st.color_picker(
                    t(lang, "custom_text_label"),
                    value=st.session_state.get("custom_text") or preset["text"],
                    key="settings-text-picker",
                )
            if picked_bg != (st.session_state.get("custom_bg") or preset["bg"]):
                st.session_state["custom_bg"] = picked_bg
                st.rerun()
            if picked_text != (st.session_state.get("custom_text") or preset["text"]):
                st.session_state["custom_text"] = picked_text
                st.rerun()

            if st.button(
                t(lang, "reset_theme_btn"),
                key="reset-theme-btn",
                width="stretch",
            ):
                st.session_state["theme_mode"] = "system"
                st.session_state["custom_bg"] = ""
                st.session_state["custom_text"] = ""
                st.session_state.pop("settings-theme-control", None)
                st.session_state.pop("settings-bg-picker", None)
                st.session_state.pop("settings-text-picker", None)
                st.rerun()

            st.divider()
            st.markdown(f"**{t(lang, 'shortcuts_heading')}**")
            st.caption(t(lang, "shortcut_hint"))
            with st.form(key="settings-shortcuts-form"):
                raw_toggle = st.text_input(
                    t(lang, "shortcut_toggle_label"),
                    value=toggle_disp,
                    key="sc-toggle-input",
                )
                raw_focus = st.text_input(
                    t(lang, "shortcut_focus_label"),
                    value=focus_disp,
                    key="sc-focus-input",
                )
                apply_sc, reset_sc = st.columns(2)
                save_clicked = apply_sc.form_submit_button(
                    t(lang, "confirm_btn"),
                    type="primary",
                    width="stretch",
                )
                reset_clicked = reset_sc.form_submit_button(
                    t(lang, "reset_shortcuts_btn"),
                    width="stretch",
                )
            if save_clicked:
                valid, err_msg = validate_shortcut_pair(raw_toggle, raw_focus, lang=lang)
                if not valid:
                    st.session_state["shortcut_validation_err"] = err_msg
                else:
                    st.session_state["shortcut_validation_err"] = None
                    st.session_state["shortcuts"] = {
                        "toggle_chat": normalize_shortcut_combo(raw_toggle),
                        "focus_chat": normalize_shortcut_combo(raw_focus),
                    }
                    _log_event(
                        "INFO",
                        f"[SHORTCUT] Updated toggle={st.session_state['shortcuts']['toggle_chat']}, "
                        f"focus={st.session_state['shortcuts']['focus_chat']}",
                    )
                    st.rerun()
            if reset_clicked:
                st.session_state["shortcut_validation_err"] = None
                st.session_state["shortcuts"] = dict(DEFAULT_SHORTCUTS)
                st.session_state.pop("sc-toggle-input", None)
                st.session_state.pop("sc-focus-input", None)
                st.rerun()
            if st.session_state.get("shortcut_validation_err"):
                st.error(st.session_state["shortcut_validation_err"])


def _render_sidebar(
    store: DraftDocumentStore,
    chroma_store: ChromaVectorStore,
    workspaces: dict[str, dict],
    lang: str,
) -> tuple[bool, str, str, str, bool]:
    """Render full-height Sidebar with AI Provider, Auto TTS (ON), Metrics, and Terminal Log."""
    with st.sidebar:
        st.subheader(t(lang, "sidebar_title"))
        st.caption(t(lang, "sidebar_subtitle"))

        st.markdown(f"**{t(lang, 'provider_section')}**")
        network_choice = st.selectbox(
            t(lang, "network_mode"),
            options=["online", "offline"],
            index=0,
            format_func=lambda m: f"🌐 {t(lang, 'online_mode')}"
            if m == "online"
            else f"🔒 {t(lang, 'offline_mode')}",
            key="network-mode-select",
        )
        online_mode = network_choice == "online"

        default_prov = "ollama" if not online_mode else detect_default_provider()
        provider_options = list(PROVIDER_LABELS)
        selected_provider = st.selectbox(
            t(lang, "llm_provider"),
            options=provider_options,
            index=(
                provider_options.index(default_prov)
                if default_prov in provider_options
                else 0
            ),
            format_func=lambda p: PROVIDER_LABELS[p],
            key="llm-provider-select",
        )

        sidebar_alerts: list[tuple[str, str, str, str]] = []
        if not online_mode and selected_provider != "ollama":
            sidebar_alerts.append(
                (
                    "warning",
                    "Offline Mode Guardrail",
                    "🔒 Offline Mode chỉ cho phép dùng provider nội bộ `Ollama (Local Offline)` + `ChromaDB`.",
                    "providers.py",
                )
            )

        if selected_provider == "ollama":
            ollama_status = inspect_ollama_service()
            if ollama_status.reachable and ollama_status.models:
                model_name = st.selectbox(
                    "Ollama local model",
                    options=list(ollama_status.models),
                    key="sidebar-ollama-model-select",
                )
                st.caption(
                    f"✅ Dịch vụ Ollama đang hoạt động tại `{ollama_status.api_root}` "
                    f"({len(ollama_status.models)} model cục bộ)."
                )
            else:
                model_name = st.text_input(
                    "Ollama local model",
                    value=DEFAULT_OLLAMA_MODEL,
                    key="sidebar-ollama-model-input",
                )
                if ollama_status.error_message:
                    sidebar_alerts.append(
                        ("warning", "Ollama Local", ollama_status.error_message, "ollama")
                    )
        elif selected_provider == "huggingface":
            model_name = st.text_input(
                "Hugging Face model ID",
                value=DEFAULT_HF_LLM_MODEL,
                key="sidebar-hf-model-input",
            )
            hf_ready, hf_msg = inspect_provider_readiness("huggingface", online_mode)
            if not hf_ready and hf_msg:
                sidebar_alerts.append(
                    ("warning", "Hugging Face Token", hf_msg, ".env")
                )
        else:
            try:
                active_key = get_api_key(selected_provider)
            except Exception:
                active_key = ""

            if (
                selected_provider == "openai_stu"
                and active_key
                and not active_key.startswith("sk-")
            ):
                sidebar_alerts.append(
                    (
                        "error",
                        "Lỗi xác thực 401 (STU Gateway)",
                        format_authentication_error_message(
                            "LiteLLM Virtual Key expected to start with 'sk-'",
                            provider="openai_stu",
                        ),
                        ".env",
                    )
                )
            elif selected_provider == "gemini" and active_key.startswith("sk-"):
                sidebar_alerts.append(
                    (
                        "error",
                        "Lỗi xác thực API Key (Gemini)",
                        format_authentication_error_message(
                            "API_KEY_INVALID",
                            provider="gemini",
                        ),
                        ".env",
                    )
                )

            if selected_provider == "gemini":
                gemini_candidates = [
                    m for m in MODELS_CONFIG if m.casefold().startswith("gemini-")
                ] or list(DEFAULT_MODELS_CONFIG.keys())
                preferred_model = (
                    DEFAULT_MODEL
                    if DEFAULT_MODEL in gemini_candidates
                    else gemini_candidates[0]
                )
                model_name = st.selectbox(
                    t(lang, "model_label"),
                    options=gemini_candidates,
                    index=gemini_candidates.index(preferred_model),
                    format_func=lambda model: (
                        f"{model} - "
                        f"{MODELS_CONFIG.get(model, DEFAULT_MODELS_CONFIG.get(model, {'max_rpd': 50, 'rpm': 5}))['max_rpd']} RPD, "
                        f"{MODELS_CONFIG.get(model, DEFAULT_MODELS_CONFIG.get(model, {'max_rpd': 50, 'rpm': 5}))['rpm']} RPM"
                    ),
                    key="sidebar-gemini-model-select",
                )
            else:
                supported_models = get_token_supported_models()
                ordered_models = sorted(
                    MODELS_CONFIG,
                    key=lambda m: (0 if is_model_supported_by_token(m) else 1),
                )
                preferred_model = get_default_model()
                model_name = st.selectbox(
                    t(lang, "model_label"),
                    options=ordered_models,
                    index=(
                        ordered_models.index(preferred_model)
                        if preferred_model in ordered_models
                        else 0
                    ),
                    format_func=lambda model: (
                        (
                            "✅ "
                            if supported_models and is_model_supported_by_token(model)
                            else (
                                "⚠️ "
                                if not is_model_supported_by_token(model)
                                else ""
                            )
                        )
                        + f"{model} - {MODELS_CONFIG[model]['max_rpd']} RPD, "
                        f"{MODELS_CONFIG[model]['rpm']} RPM"
                        + (
                            ""
                            if is_model_supported_by_token(model)
                            else " (Token hiện tại không hỗ trợ)"
                        )
                    ),
                    key="sidebar-stu-model-select",
                )
                discovery_err = get_last_model_discovery_error()
                if supported_models:
                    st.caption(
                        f"✅ **Model Token hỗ trợ:** `{', '.join(supported_models)}`"
                    )
                elif discovery_err and (
                    "401" in discovery_err
                    or "api_key" in discovery_err.casefold()
                    or "virtual key" in discovery_err.casefold()
                ):
                    sidebar_alerts.append(
                        (
                            "warning",
                            "Token Discovery Error",
                            format_authentication_error_message(
                                discovery_err,
                                provider=selected_provider,
                            ),
                            "get_token_supported_models",
                        )
                    )
                if not is_model_supported_by_token(model_name):
                    sidebar_alerts.append(
                        (
                            "warning",
                            "Unsupported Model (403)",
                            format_unsupported_model_message(model_name),
                            "is_model_supported_by_token",
                        )
                    )

        rag_options = list(RAG_MODE_LABELS)
        selected_rag_mode = st.selectbox(
            t(lang, "rag_mode"),
            options=rag_options,
            index=0,
            format_func=lambda r: RAG_MODE_LABELS[r],
            key="rag-mode-select",
        )

        enable_tts = st.toggle(
            f"🔊 {t(lang, 'auto_tts_label')}",
            value=True,
            help=t(lang, "auto_tts_help"),
            key="enable-tts-toggle",
        )

        for alert_kind, alert_title, alert_msg, alert_src in sidebar_alerts:
            st.markdown(
                render_status_banner_html(
                    alert_title, alert_msg, kind=alert_kind, source_hint=alert_src
                ),
                unsafe_allow_html=True,
            )

        if st.button(
            f"📄 {t(lang, 'system_prompt_btn')} ↗",
            key="open-prompt-dialog-btn",
            width="stretch",
        ):
            st.session_state["show_prompt_modal"] = True

        st.divider()
        documents = store.list_documents()
        repo_cnt = sum(item.source_kind == "repository" for item in documents)
        draft_cnt = sum(item.status == "draft" for item in documents)
        chunk_cnt = chroma_store.count()
        st.markdown(f"**📚 {t(lang, 'library_section')}**")
        st.markdown(
            "<div style='display:grid;grid-template-columns:repeat(3,1fr);gap:6px;text-align:center;"
            "margin:4px 0 6px 0;'>"
            "<div style='padding:6px 4px;border-radius:8px;border:1px solid rgba(148,163,184,0.28);'>"
            f"<div style='font-size:15px;font-weight:700;'>{repo_cnt}</div>"
            f"<div style='font-size:12px;opacity:0.75;'>{html.escape(t(lang, 'repo_docs'))}</div></div>"
            "<div style='padding:6px 4px;border-radius:8px;border:1px solid rgba(148,163,184,0.28);'>"
            f"<div style='font-size:15px;font-weight:700;'>{draft_cnt}</div>"
            f"<div style='font-size:12px;opacity:0.75;'>{html.escape(t(lang, 'drafts_label'))}</div></div>"
            "<div style='padding:6px 4px;border-radius:8px;border:1px solid rgba(148,163,184,0.28);'>"
            f"<div style='font-size:15px;font-weight:700;'>{chunk_cnt}</div>"
            "<div style='font-size:12px;opacity:0.75;'>Chunks</div></div>"
            "</div>",
            unsafe_allow_html=True,
        )
        chroma_engine = (
            "PersistentClient (Cosine HNSW)"
            if chroma_store.is_native_chromadb
            else "In-Memory Cosine Store"
        )
        st.caption(f"Vector: `{chroma_engine}` · SQLite: `scandocagent.sqlite3`")

        btn_rescan, btn_reload = st.columns(2)
        if btn_rescan.button(
            t(lang, "rescan_repo"), key="btn-rescan-repo", width="stretch"
        ):
            try:
                _log_event("INFO", "[INDEX] Quét lại tài liệu repository...")
                with st.spinner("Đang quét lại SQLite + ChromaDB...", show_time=True):
                    reindexed_count = store.index_repository_documents()
                    chroma_store.index_references(
                        load_repository_references(),
                        workspace_tag="repo_catalog",
                    )
                st.session_state["catalog_indexed"] = True
                st.session_state["library_error_banner"] = None
                _log_event("DONE", f"[INDEX-DONE] Đã quét lại {reindexed_count} tài liệu.")
                st.rerun()
            except Exception as error:
                err_msg = f"Không thể cập nhật thư viện: {error}"
                _log_event("ERROR", err_msg)
                st.session_state["library_error_banner"] = err_msg

        if btn_reload.button(
            t(lang, "reload_env"), key="btn-reload-env", width="stretch"
        ):
            sync_env_and_models(force=True)
            _log_event("INFO", "[ENV] Đã nạp lại .env và kiểm tra quyền Token.")
            st.rerun()

        if st.session_state.get("library_error_banner"):
            st.markdown(
                render_status_banner_html(
                    "Lỗi thư viện / ChromaDB",
                    st.session_state["library_error_banner"],
                    kind="error",
                    source_hint="ChromaVectorStore / DraftDocumentStore",
                ),
                unsafe_allow_html=True,
            )

        st.divider()
        in_tok, out_tok, total_tok = _compute_token_totals(workspaces)
        st.markdown(f"**📊 {t(lang, 'token_section')}**")
        st.markdown(
            "<div style='display:flex;justify-content:space-between;align-items:center;"
            "padding:6px 10px;border-radius:8px;border:1px solid rgba(148,163,184,0.28);"
            "font-size:12px;margin:4px 0 6px 0;'>"
            f"<span>In: <b>{in_tok:,}</b></span>"
            f"<span>Out: <b>{out_tok:,}</b></span>"
            f"<span>Σ: <b>{total_tok:,}</b></span>"
            "</div>",
            unsafe_allow_html=True,
        )

        if workspaces:
            if not st.session_state.get("confirm_clear_all", False):
                if st.button(
                    f"🗑️ {t(lang, 'clear_all_tabs')}",
                    key="clear-all-request-btn",
                    width="stretch",
                ):
                    st.session_state["confirm_clear_all"] = True
                    st.rerun()
            else:
                st.warning(t(lang, "confirm_clear_all"))
                yes_c, no_c = st.columns(2)
                if yes_c.button(
                    t(lang, "confirm_btn"),
                    key="clear-all-confirm-btn",
                    type="primary",
                    width="stretch",
                ):
                    st.session_state["analysis_workspaces"] = {}
                    st.session_state["active_workspace_id"] = None
                    st.session_state["confirm_clear_all"] = False
                    _log_event("WARN", "[WORKSPACE] Đã xóa tất cả tab kết quả.")
                    st.rerun()
                if no_c.button(
                    t(lang, "cancel_btn"),
                    key="clear-all-cancel-btn",
                    width="stretch",
                ):
                    st.session_state["confirm_clear_all"] = False
                    st.rerun()

        st.divider()
        term_head_col, term_clear_col, term_toggle_col = st.columns(
            [4.5, 2.5, 2.5], vertical_alignment="center"
        )
        term_head_col.markdown(f"**`>_` {t(lang, 'terminal_title')}**")
        term_visible = st.session_state.get("terminal_visible", True)
        if term_visible:
            if term_clear_col.button(
                t(lang, "clear_terminal"),
                key="sidebar-terminal-clear-btn",
                width="stretch",
            ):
                st.session_state["terminal_logs"] = []
                st.rerun()
        if term_toggle_col.button(
            t(lang, "hide_terminal") if term_visible else t(lang, "show_terminal"),
            key="sidebar-terminal-toggle-btn",
            width="stretch",
        ):
            st.session_state["terminal_visible"] = not term_visible
            st.rerun()
        if term_visible:
            st.markdown(
                render_terminal_html(
                    st.session_state.get("terminal_logs", []),
                    empty_text=t(lang, "terminal_empty"),
                ),
                unsafe_allow_html=True,
            )

    return online_mode, selected_provider, model_name, selected_rag_mode, enable_tts


def _render_role_output_content(
    workspace: dict,
    workspace_id: str,
    role: str,
    lang: str,
) -> None:
    """Render normalized output content + quick Type filters when viewing Tester."""
    output_md = workspace["outputs"][role]
    token_usage = workspace.get("token_usage", {}).get(role)
    if token_usage:
        out_tok = token_usage.get("candidates_tokens", token_usage.get("candidates_token", 0))
        st.caption(
            f"📊 **Input:** {token_usage.get('prompt_tokens', 0):,} | "
            f"**Output:** {out_tok:,} | "
            f"**Total:** {token_usage.get('total_tokens', 0):,}"
        )

    parsed_table = parse_tester_table(output_md) if role == "tester" else None
    current_filter = st.session_state.get("tester_type_filter", "ALL")

    if parsed_table and parsed_table.types:
        filter_options = ["ALL", *parsed_table.types]
        if current_filter not in filter_options:
            current_filter = "ALL"
            st.session_state["tester_type_filter"] = "ALL"

        filter_key = f"tester-filter-{workspace_id}"
        chosen_filter = st.segmented_control(
            t(lang, "filter_type_label"),
            options=filter_options,
            default=current_filter,
            format_func=lambda f: t(lang, "filter_all") if f == "ALL" else f,
            key=filter_key,
        )
        if chosen_filter is None:
            st.session_state[filter_key] = current_filter
            st.rerun()
        if chosen_filter != st.session_state.get("tester_type_filter"):
            st.session_state["tester_type_filter"] = chosen_filter
            current_filter = chosen_filter

        filtered_rows = filter_tester_rows(parsed_table, current_filter)
        if current_filter != "ALL":
            st.caption(
                f"{len(filtered_rows)}/{len(parsed_table.rows)} test cases "
                f"(Type: `{current_filter}`)"
            )
            header_line = "| " + " | ".join(parsed_table.headers) + " |"
            sep_line = "| " + " | ".join("---" for _ in parsed_table.headers) + " |"
            body_lines = [
                "| "
                + " | ".join(
                    str(row.get(col, ""))
                    .replace("|", "\\|")
                    .replace("\r\n", "<br>")
                    .replace("\n", "<br>")
                    for col in parsed_table.headers
                )
                + " |"
                for row in filtered_rows
            ]
            st.markdown("\n".join([header_line, sep_line, *body_lines]))
            return

    st.markdown(normalize_markdown_output(output_md))


def _render_floating_controls_and_shortcuts(
    lang: str,
    chat_open: bool,
    *,
    has_workspaces: bool = True,
) -> None:
    """Render hidden chat proxy button, bottom-right quick stack, and keyboard JS."""
    if has_workspaces:
        if st.button("Toggle Chat Proxy", key="chat-fab-proxy-btn"):
            st.session_state["chat_open"] = not st.session_state.get("chat_open", True)
            st.rerun()

    shortcuts = st.session_state.get("shortcuts", DEFAULT_SHORTCUTS)
    toggle_disp = format_shortcut_display(shortcuts["toggle_chat"])
    chat_title_attr = html.escape(f"{t(lang, 'toggle_chat_tip')} ({toggle_disp})")
    top_title_attr = html.escape(t(lang, "scroll_top"))
    badge_dot = (
        '<span style="position:absolute;top:4px;right:4px;width:8px;height:8px;'
        'border-radius:50%;background:#22c55e;"></span>'
        if chat_open
        else ""
    )
    chat_fab_html = (
        f'<button type="button" class="scandoc-fab-chat" title="{chat_title_attr}" '
        f'aria-label="{chat_title_attr}" style="position:relative;">💬{badge_dot}</button>'
        if has_workspaces
        else ""
    )

    st.html(
        f'<nav class="scandoc-quick-nav" aria-label="Quick controls">'
        f"{chat_fab_html}"
        f'<button type="button" class="scandoc-fab-top" title="{top_title_attr}" '
        f'aria-label="{top_title_attr}">↑</button>'
        f"</nav>"
    )
    st.html(
        build_keyboard_shortcuts_js(
            toggle_shortcut=shortcuts["toggle_chat"],
            focus_shortcut=shortcuts["focus_chat"],
        ),
        unsafe_allow_javascript=True,
    )


def main() -> None:
    st.set_page_config(page_title="ScanDocAgent", page_icon="📄", layout="wide")
    _init_ui_session_state()
    sync_env_and_models()

    lang = st.session_state["ui_lang"]
    workspaces = st.session_state.setdefault("analysis_workspaces", {})

    st.html(
        build_custom_theme_css(
            theme_mode=st.session_state["theme_mode"],
            custom_bg=st.session_state["custom_bg"] or None,
            custom_text=st.session_state["custom_text"] or None,
            sidebar_visible=st.session_state["sidebar_visible"],
            chat_open=bool(workspaces) and st.session_state["chat_open"],
            chat_full_view=st.session_state["chat_full_view"],
            chat_view_mode=_get_chat_view_mode(),
            output_full_view=st.session_state["output_full_view"],
        )
    )

    store = _get_document_store()
    chroma_store = _get_chroma_store()
    if not st.session_state.get("catalog_indexed"):
        try:
            _log_event("INFO", "[INDEX] Bắt đầu quét và lập chỉ mục tài liệu nguồn...")
            with st.spinner(
                "Đang quét và lập chỉ mục tài liệu nguồn (SQLite + ChromaDB)...",
                show_time=True,
            ):
                indexed_count = store.index_repository_documents()
                repo_refs = load_repository_references()
                chroma_store.index_references(repo_refs, workspace_tag="repo_catalog")
            st.session_state["catalog_indexed"] = True
            st.session_state["indexed_count"] = indexed_count
            _log_event("DONE", f"[INDEX-DONE] Đã lập chỉ mục {indexed_count} tài liệu.")
        except Exception as error:
            err_msg = f"Không thể lập chỉ mục tài liệu trong repository: {error}"
            _log_event("ERROR", err_msg)
            st.session_state["library_error_banner"] = err_msg
            _set_app_error("Lỗi lập chỉ mục Repository", err_msg, source_hint="DraftDocumentStore")
            st.error(err_msg)

    _render_top_header(lang)

    online_mode, selected_provider, model_name, selected_rag_mode, enable_tts = (
        _render_sidebar(store, chroma_store, workspaces, lang)
    )

    st.subheader(t(lang, "section_1_title"))
    col_files, col_conv, col_roles = st.columns([5, 3, 4], vertical_alignment="top")

    with col_files:
        uploaded_files = st.file_uploader(
            t(lang, "dd_files_label"),
            type=["md", "txt"],
            accept_multiple_files=True,
            key="dd-files-uploader",
        )
        sample_dir = AGENT_DOCUMENT_DIR.parent / "input_document"
        sample_paths = sorted(sample_dir.glob("*.md")) if sample_dir.is_dir() else []
        selected_sample_names = st.multiselect(
            t(lang, "sample_picker_label"),
            options=[p.name for p in sample_paths],
            default=[],
            key="sample-dd-select",
        )
        effective_uploads = list(uploaded_files or [])
        if not effective_uploads and selected_sample_names:
            sample_lookup = {p.name: p for p in sample_paths}
            effective_uploads = [
                _RepoSampleFile(sample_lookup[name])
                for name in selected_sample_names
                if name in sample_lookup
            ]
        st.caption(t(lang, "files_hint"))

    with col_conv:
        conversation_log_files = st.file_uploader(
            t(lang, "conv_log_label"),
            type=["md"],
            accept_multiple_files=True,
            key="conversation-log-upload",
        )
        st.caption(t(lang, "conv_log_hint"))

    with col_roles:
        selected_roles = st.multiselect(
            t(lang, "roles_label"),
            options=list(ROLE_LABELS),
            default=list(ROLE_LABELS),
            format_func=lambda role: ROLE_LABELS[role],
            key="analysis-roles",
        )
        if selected_provider == "ollama":
            max_files_for_model = min(MAX_FILES_PER_BATCH, 3) if selected_roles else None
        elif selected_provider == "huggingface":
            max_files_for_model = min(MAX_FILES_PER_BATCH, 2) if selected_roles else None
        elif selected_provider == "gemini" and model_name not in MODELS_CONFIG:
            max_files_for_model = min(MAX_FILES_PER_BATCH, 3) if selected_roles else None
        else:
            max_files_for_model = _max_files_for_roles(model_name, selected_roles)

        if max_files_for_model is None:
            st.caption(
                "Chọn ít nhất một role để tính giới hạn batch."
                if lang == "vi"
                else "Select at least one role to compute batch limit."
            )
        else:
            st.caption(
                f"Giới hạn batch: tối đa **{max_files_for_model} file** cho "
                f"{len(selected_roles)} role (đang chọn **{len(effective_uploads)}**)."
                if lang == "vi"
                else f"Batch limit: max **{max_files_for_model} files** for "
                f"{len(selected_roles)} roles (**{len(effective_uploads)}** selected)."
            )

        analyze_clicked = st.button(
            t(lang, "analyze_btn"),
            type="primary",
            key="run-analyze-btn",
            width="stretch",
        )

    # Persistent Process Progress Card + Dismissible App Error Alert Banner
    progress_slot = st.empty()
    err_slot = st.empty()

    if analyze_clicked:
        provider_ready, provider_err = inspect_provider_readiness(
            selected_provider,
            online_mode=online_mode,
            model_name=model_name,
        )
        model_supported = not (
            selected_provider == "openai_stu"
            and not is_model_supported_by_token(model_name)
        )
        validation = validate_batch_preflight(
            file_count=len(effective_uploads),
            selected_roles=selected_roles,
            has_conversation_log=bool(conversation_log_files),
            max_files_allowed=max_files_for_model,
            provider_ready=provider_ready,
            provider_error=provider_err,
            model_supported=model_supported,
            unsupported_model_message=format_unsupported_model_message(model_name),
        )
        if not validation.ok:
            msg = validation.message or "Dữ liệu đầu vào chưa hợp lệ."
            _log_event("WARN" if validation.kind == "warning" else "ERROR", f"[PREFLIGHT] {msg}")
            _set_app_error(
                t(lang, "error_title"),
                msg,
                kind=validation.kind or "error",
                source_hint="validate_batch_preflight",
            )
            _update_progress_state(0, 1, msg, 0.0, "error")
        else:
            _run_analysis_batch(
                effective_uploads,
                conversation_log_files,
                selected_roles,
                model_name,
                store,
                workspaces,
                provider=selected_provider,
                online_mode=online_mode,
                rag_mode=selected_rag_mode,
                enable_tts=enable_tts,
                progress_slot=progress_slot,
            )

    progress_slot.markdown(
        render_progress_card_html(st.session_state["last_progress_snapshot"]),
        unsafe_allow_html=True,
    )

    app_err = st.session_state.get("app_error_banner")
    if app_err:
        with err_slot.container():
            b_col, d_col = st.columns([9, 1], vertical_alignment="center")
            b_col.markdown(
                render_status_banner_html(
                    app_err["title"],
                    app_err["message"],
                    kind=app_err.get("kind", "error"),
                    source_hint=app_err.get("source_hint"),
                ),
                unsafe_allow_html=True,
            )
            if d_col.button(t(lang, "dismiss_btn"), key="dismiss-app-error-btn", width="stretch"):
                _clear_app_error()
                st.rerun()

    if st.session_state.pop("show_prompt_modal", False):
        _open_system_prompt_dialog(selected_roles, lang=lang)

    st.divider()
    if not workspaces:
        st.info(t(lang, "empty_results_info"))
        _render_floating_controls_and_shortcuts(lang, chat_open=False, has_workspaces=False)
        return

    st.subheader(t(lang, "section_2_title"))
    workspace_ids = list(workspaces)
    active_ws_id = st.session_state.get("active_workspace_id")
    if active_ws_id not in workspaces:
        active_ws_id = workspace_ids[-1]
        st.session_state["active_workspace_id"] = active_ws_id

    ws_cols = st.columns(len(workspace_ids))
    for idx, (col, ws_id) in enumerate(zip(ws_cols, workspace_ids)):
        ws_item = workspaces[ws_id]
        label = f"{ws_item['source_name']} · {idx + 1}"
        if col.button(
            label,
            key=f"ws-pill-{ws_id}",
            type="primary" if ws_id == active_ws_id else "secondary",
            width="stretch",
        ):
            st.session_state["active_workspace_id"] = ws_id
            st.session_state["confirm_clear_chat"] = False
            st.rerun()

    workspace = workspaces[active_ws_id]
    prov_label = PROVIDER_LABELS.get(
        workspace.get("provider", "auto"), workspace.get("provider", "auto")
    )
    rag_label = RAG_MODE_LABELS.get(
        workspace.get("rag_mode", "bm25"), workspace.get("rag_mode", "bm25")
    )
    st.caption(
        f"Nguồn: `{workspace['source_path']}` · Provider: `{prov_label}` · "
        f"Model: `{workspace['model']}` · RAG: `{rag_label}` · "
        f"Chunks: `{workspace.get('chroma_chunks', 0)}`"
    )

    with st.expander(t(lang, "context_preview_btn")):
        for reference in workspace["references"]:
            st.markdown(f"- `{reference.source_path}`")

    available_roles = [r for r in ROLE_LABELS if r in workspace.get("outputs", {})]
    errored_roles = workspace.get("errors", {})
    visible_roles = [
        r for r in ROLE_LABELS if r in workspace.get("outputs", {}) or r in errored_roles
    ] or list(ROLE_LABELS)

    active_role = st.session_state.get("active_role")
    if active_role not in visible_roles:
        active_role = available_roles[0] if available_roles else visible_roles[0]
        st.session_state["active_role"] = active_role

    role_cols = st.columns(len(visible_roles))
    for col, role_key in zip(role_cols, visible_roles):
        has_err = role_key in errored_roles and role_key not in workspace.get("outputs", {})
        prefix = "✕" if has_err else "✓"
        if col.button(
            f"{prefix} {ROLE_LABELS[role_key]}",
            key=f"role-pill-{active_ws_id}-{role_key}",
            type="primary" if role_key == active_role else "secondary",
            width="stretch",
        ):
            st.session_state["active_role"] = role_key
            st.session_state["confirm_clear_chat"] = False
            st.rerun()

    # Main Output Pane (supports non-overlapping ⤢ Full View)
    with st.container(border=True, key="output-pane-box"):
        tb_title, tb_dl, tb_full = st.columns([6, 2, 2], vertical_alignment="center")
        tb_title.markdown(f"**`{OUTPUT_FILENAMES.get(active_role, active_role + '.md')}`**")

        if active_role in workspace.get("outputs", {}):
            tb_dl.download_button(
                label=t(lang, "download_md"),
                data=workspace["outputs"][active_role],
                file_name=OUTPUT_FILENAMES[active_role],
                mime="text/markdown",
                key=f"download-{active_ws_id}-{active_role}",
                width="stretch",
            )

        out_full = st.session_state.get("output_full_view", False)
        full_btn_label = t(lang, "exit_full_view") if out_full else t(lang, "full_view")
        if tb_full.button(
            full_btn_label,
            key="output-fullview-toggle-btn",
            type="primary" if out_full else "secondary",
            width="stretch",
        ):
            st.session_state["output_full_view"] = not out_full
            st.rerun()

        if not available_roles:
            st.markdown(
                render_status_banner_html(
                    "Không tạo được output nào cho file này.",
                    f"Tất cả vai trò cho `{workspace['source_name']}` đều thất bại.",
                    kind="error",
                    source_hint="analyze_document",
                ),
                unsafe_allow_html=True,
            )
            for err_role, err_msg in errored_roles.items():
                st.markdown(
                    render_status_banner_html(
                        f"{ROLE_LABELS.get(err_role, err_role)} ({OUTPUT_FILENAMES.get(err_role, err_role)})",
                        err_msg,
                        kind="error",
                    ),
                    unsafe_allow_html=True,
                )
        elif active_role in errored_roles and active_role not in workspace["outputs"]:
            st.markdown(
                render_status_banner_html(
                    f"Không thể phân tích đầu ra {ROLE_LABELS[active_role]}",
                    errored_roles[active_role],
                    kind="error",
                    source_hint=f"{workspace['source_name']} -> {ROLE_LABELS[active_role]}",
                ),
                unsafe_allow_html=True,
            )
        elif active_role in workspace["outputs"]:
            _render_role_output_content(workspace, active_ws_id, active_role, lang)

    # Viewport-Fixed Sticky Floating Chat Overlay (highest priority layer over page & Output Full View)
    with st.container(border=True, key="floating-chat-panel"):
        chat_mode = _get_chat_view_mode()
        chat_half = chat_mode == "half"
        chat_full = chat_mode == "full"
        c_title, c_dl, c_clear, c_half, c_full, c_min = st.columns(
            [2.9, 1.8, 1.2, 1.4, 1.3, 1.4], vertical_alignment="center"
        )
        c_title.markdown(
            f"**💬 {t(lang, 'chat_title_prefix')} ({ROLE_LABELS.get(active_role, active_role)})**"
        )
        role_history = workspace["chat_histories"].get(active_role, [])
        if role_history:
            c_dl.download_button(
                "⬇ .md",
                data=render_chat_log(workspace["source_name"], active_role, role_history),
                file_name=_chat_log_filename(workspace, active_role),
                mime="text/markdown",
                key=f"chat-log-{active_ws_id}-{active_role}",
                width="stretch",
            )

        pending_chat = workspace.get("pending_chat_tasks", {}).get(active_role)
        if c_clear.button(
            "🗑️",
            key=f"clear-chat-req-{active_ws_id}-{active_role}",
            disabled=pending_chat is not None,
            help=t(lang, "clear_chat"),
            width="stretch",
        ):
            st.session_state["confirm_clear_chat"] = not st.session_state.get(
                "confirm_clear_chat", False
            )
            st.rerun()

        if c_half.button(
            "1/2",
            key="floating-chat-halfview-btn",
            type="primary" if chat_half else "secondary",
            help=t(lang, "exit_half_view") if chat_half else t(lang, "half_view"),
            width="stretch",
        ):
            _set_chat_view_mode("compact" if chat_half else "half")
            st.rerun()

        if c_full.button(
            "⤡" if chat_full else "⤢",
            key="floating-chat-fullview-btn",
            type="primary" if chat_full else "secondary",
            help=t(lang, "exit_full_view") if chat_full else t(lang, "full_view"),
            width="stretch",
        ):
            _set_chat_view_mode("compact" if chat_full else "full")
            st.rerun()

        if c_min.button(
            t(lang, "collapse_chat"),
            key="floating-chat-collapse-btn",
            help=t(lang, "toggle_chat_tip"),
            width="stretch",
        ):
            st.session_state["chat_open"] = False
            st.rerun()

        if st.session_state.get("confirm_clear_chat", False):
            st.warning(
                "Xóa lịch sử chat của role này?"
                if lang == "vi"
                else "Clear chat history for this role?"
            )
            cy, cn = st.columns(2)
            if cy.button(
                t(lang, "confirm_btn"),
                key="confirm-clear-chat-yes",
                type="primary",
                width="stretch",
            ):
                role_history.clear()
                workspace["pending_research"].pop(active_role, None)
                workspace["chat_errors"].pop(active_role, None)
                workspaces[active_ws_id] = workspace
                _save_workspaces(workspaces)
                st.session_state["confirm_clear_chat"] = False
                _log_event("INFO", f"[CHAT] Cleared history for {ROLE_LABELS[active_role]}.")
                st.rerun()
            if cn.button(
                t(lang, "cancel_btn"),
                key="confirm-clear-chat-no",
                width="stretch",
            ):
                st.session_state["confirm_clear_chat"] = False
                st.rerun()

        if active_role in workspace.get("outputs", {}):
            _render_chat_body(active_ws_id, active_role, lang, chat_mode)
        else:
            st.info(
                f"Vai trò {ROLE_LABELS.get(active_role, active_role)} chưa có kết quả phân tích để đối chiếu."
                if lang == "vi"
                else f"No analysis output available yet for {ROLE_LABELS.get(active_role, active_role)}."
            )

    _render_floating_controls_and_shortcuts(
        lang,
        chat_open=st.session_state.get("chat_open", True),
        has_workspaces=True,
    )


if __name__ == "__main__":
    main()
