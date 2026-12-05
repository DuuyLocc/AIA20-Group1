import json
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TypeVar

from google import genai
from google.genai import errors, types
from openai import APIConnectionError, APIStatusError, OpenAI

from .config import (
    DEFAULT_MODEL,
    MODELS_CONFIG,
    format_authentication_error_message,
    format_unsupported_model_message,
    get_api_key,
    get_base_url,
    reserve_model_request,
)
from .context_resolver import (
    CONVERSATION_LOG_LABEL,
    GENERATED_OUTPUT_LABEL,
    ResolvedReference,
)
from .markdown_parser import ParsedDocument
from .output import OUTPUT_FILENAMES
from .prompts import (
    build_chat_instruction,
    build_document_context,
    build_research_instruction,
    build_role_instruction,
)
from .providers import resolve_provider_connection
from .retrieval import search_internal_documents

_COUNT_TERMS = ("bao nhiêu", "số lượng", "đếm", "how many", "count")
_ABNORMAL_TERMS = ("abnormal", "bất thường", "bat thuong")

_CHAT_RESPONSE_SCHEMA = types.Schema(
    type="OBJECT",
    properties={
        "answerable": types.Schema(type="BOOLEAN"),
        "answer": types.Schema(type="STRING"),
        "sources": types.Schema(
            type="ARRAY",
            items=types.Schema(type="STRING"),
        ),
    },
    required=["answerable", "answer", "sources"],
)
MAX_CHAT_HISTORY_MESSAGES = 24
_CHAT_RETRY_DELAYS_SECONDS = (1, 2)
_ResponseT = TypeVar("_ResponseT")
_SEARCH_TOOL_DESCRIPTION = (
    "Tìm các đoạn liên quan trong tài liệu nguồn và output được tạo "
    "cho cuộc hội thoại hiện tại. Với test_cases.md, kèm số lượng "
    "case theo Type để trả lời câu hỏi đếm. Chỉ truy xuất nội dung "
    "được cung cấp."
)
_SEARCH_TOOL = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="search_internal_docs",
            description=_SEARCH_TOOL_DESCRIPTION,
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "query": types.Schema(
                        type="STRING",
                        description="Từ khóa hoặc câu hỏi cần tìm trong tài liệu.",
                    )
                },
                required=["query"],
            ),
        )
    ]
)
_OPENAI_SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "search_internal_docs",
        "description": _SEARCH_TOOL_DESCRIPTION,
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Từ khóa hoặc câu hỏi cần tìm trong tài liệu.",
                }
            },
            "required": ["query"],
        },
    },
}


@dataclass(frozen=True)
class ChatDecision:
    answerable: bool
    answer: str
    sources: tuple[str, ...]
    prompt_tokens: int = 0
    candidates_tokens: int = 0
    total_tokens: int = 0


def _parse_chat_decision(
    response_text: str | None,
    prompt_tokens: int = 0,
    candidates_tokens: int = 0,
    total_tokens: int = 0,
) -> ChatDecision:
    if not response_text or not response_text.strip():
        raise RuntimeError("Gemini không trả nội dung cho câu hỏi.")
    try:
        payload = json.loads(response_text)
    except json.JSONDecodeError as error:
        raise RuntimeError("Gemini trả về JSON không hợp lệ cho câu hỏi.") from error
    if not isinstance(payload, dict) or type(payload.get("answerable")) is not bool:
        raise RuntimeError("Gemini trả về cấu trúc phân loại câu trả lời không hợp lệ.")
    answer = payload.get("answer")
    sources = payload.get("sources")
    if not isinstance(answer, str) or not isinstance(sources, list):
        raise RuntimeError("Gemini trả về thiếu answer hoặc sources.")
    if not all(isinstance(source, str) for source in sources):
        raise RuntimeError("Gemini trả về nguồn không hợp lệ.")
    if payload["answerable"] and not answer.strip():
        raise RuntimeError("Gemini đánh dấu có thể trả lời nhưng không có nội dung.")
    return ChatDecision(
        answerable=payload["answerable"],
        answer=answer.strip(),
        sources=tuple(sources),
        prompt_tokens=prompt_tokens,
        candidates_tokens=candidates_tokens,
        total_tokens=total_tokens,
    )


def _history_contents(
    history: Sequence[tuple[str, str]],
) -> list[types.Content]:
    contents: list[types.Content] = []
    for role, text in history:
        gemini_role = "user" if role == "user" else "model"
        contents.append(
            types.Content(
                role=gemini_role,
                parts=[types.Part(text=text)],
            )
        )
    return contents


def _abnormal_count_decision(
    test_case_summary: dict[str, str],
    prompt_tokens: int = 0,
    candidates_tokens: int = 0,
    total_tokens: int = 0,
) -> ChatDecision:
    exact_abnormal_count = int(test_case_summary["abnormal_type_count"])
    if test_case_summary["has_abnormal_type"] == "True":
        answer = (
            f"Trong `{test_case_summary['source']}` có "
            f"{exact_abnormal_count} case có Type `Abnormal`."
        )
    else:
        answer = (
            f"Trong `{test_case_summary['source']}` có "
            f"{test_case_summary['non_happy_path_count']} case ngoài "
            f"`Happy Path` (Type: "
            f"{test_case_summary['non_happy_path_types']}). "
            "Mình đang hiểu “abnormal” theo cách tính này vì output "
            "không có Type `Abnormal` riêng."
        )
    return ChatDecision(
        answerable=True,
        answer=answer,
        sources=(
            f"{test_case_summary['source']}#"
            f"{test_case_summary['section']}",
        ),
        prompt_tokens=prompt_tokens,
        candidates_tokens=candidates_tokens,
        total_tokens=total_tokens,
    )


def _find_function_call(response):
    for candidate in response.candidates or ():
        content = candidate.content
        if content is None:
            continue
        for part in content.parts or ():
            if part.function_call is not None:
                return part.function_call
    return None


class UnsupportedModelError(RuntimeError):
    """Ngoại lệ khi model được chọn không được cấp quyền cho token/API key hiện tại."""


class AuthenticationConfigError(RuntimeError):
    """Ngoại lệ khi API key / Token bị từ chối xác thực (401 / sai định dạng key)."""


def _is_auth_error(status_code: int | None, raw_message: str) -> bool:
    lowered = raw_message.casefold()
    if status_code == 401:
        return True
    if any(
        token in lowered
        for token in (
            "litellm virtual key expected",
            "expected to start with 'sk-'",
            'expected to start with "sk-"',
            "api_key_invalid",
            "api key not valid",
            "invalid_api_key",
            "unauthorized",
        )
    ):
        return True
    return False


def translate_llm_api_error(
    error: Exception,
    model_name: str,
    provider: str = "auto",
) -> Exception | None:
    """Chuyển đổi các lỗi 400/401/403/404 về model/token sang thông báo tiếng Việt rõ ràng."""
    status_code: int | None = getattr(error, "status_code", None) or getattr(
        error, "code", None
    )
    raw_text = str(error)
    if _is_auth_error(status_code, raw_text):
        return AuthenticationConfigError(
            format_authentication_error_message(raw_text, provider=provider)
        )
    if provider == "ollama" and status_code == 404:
        return UnsupportedModelError(
            f"Lỗi Model Ollama (404): Model '{model_name}' chưa được tải trên máy cục bộ. "
            f"Hãy chạy lệnh 'ollama pull {model_name}' trong terminal hoặc chọn model đã cài sẵn."
        )
    if _is_model_access_error(status_code, raw_text):
        return UnsupportedModelError(
            format_unsupported_model_message(model_name, status_code=status_code)
        )
    return None


def _is_model_access_error(status_code: int | None, raw_message: str) -> bool:
    lowered = raw_message.casefold()
    if status_code == 403 and any(
        token in lowered
        for token in (
            "key_model_access_denied",
            "not available for this api key",
            "not allowed to access",
            "model",
            "permission",
        )
    ):
        return True
    if status_code == 404 and any(
        token in lowered
        for token in ("model", "not found", "does not exist", "not_found")
    ):
        return True
    if status_code == 400 and any(
        token in lowered
        for token in (
            "invalid model",
            "model_not_found",
            "not available for this api key",
            "model is not supported",
            "unsupported model",
            "'param': 'model'",
            '"param": "model"',
        )
    ):
        return True
    return False


class GeminiGenerator:
    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        api_key: str | None = None,
        base_url: str | None = None,
        provider: str = "auto",
        online_mode: bool = True,
        rag_mode: str = "bm25",
        workspace_tag: str = "default",
    ):
        self.model_name = model_name
        self.rag_mode = rag_mode
        self.workspace_tag = workspace_tag
        self.online_mode = online_mode
        self.provider = provider
        self.hf_client = None

        if provider != "auto":
            conn = resolve_provider_connection(
                provider=provider,
                online_mode=online_mode,
                api_key=api_key,
                base_url=base_url,
            )
            self.provider = conn.provider
            self.base_url = conn.base_url
            if conn.backend_kind == "openai_compat":
                self.openai_client: OpenAI | None = OpenAI(
                    base_url=conn.base_url,
                    api_key=conn.api_key,
                )
                self.client = None
            elif conn.backend_kind == "huggingface":
                from huggingface_hub import InferenceClient

                self.hf_client = InferenceClient(api_key=conn.api_key)
                self.openai_client = None
                self.client = None
            else:
                self.openai_client = None
                self.client = genai.Client(api_key=conn.api_key)
            return

        if not online_mode:
            raise ValueError(
                "Đang bật Offline Mode: hãy chọn provider 'Ollama (Local Offline)'."
            )

        resolved_base_url = (
            base_url
            if base_url is not None
            else (None if api_key is not None else get_base_url())
        )
        resolved_key = api_key or get_api_key()
        self.base_url = resolved_base_url
        if resolved_base_url:
            self.openai_client = OpenAI(
                base_url=resolved_base_url,
                api_key=resolved_key,
            )
            self.client = None
        else:
            self.openai_client = None
            self.client = genai.Client(api_key=resolved_key)

    def _reserve_request(self) -> None:
        if self.model_name in MODELS_CONFIG:
            reserve_model_request(self.model_name)

    def _call_with_retry(
        self,
        operation: Callable[[], _ResponseT],
        operation_name: str,
    ) -> _ResponseT:
        for attempt in range(len(_CHAT_RETRY_DELAYS_SECONDS) + 1):
            self._reserve_request()
            try:
                return operation()
            except errors.ClientError as error:
                translated = translate_llm_api_error(
                    error, self.model_name, provider=self.provider
                )
                if translated is not None:
                    raise translated from error
                raise
            except errors.ServerError as error:
                if error.code != 503:
                    raise
                if attempt == len(_CHAT_RETRY_DELAYS_SECONDS):
                    raise RuntimeError(
                        f"Gemini đang quá tải (503) khi {operation_name}, sau "
                        "vài lần thử lại. Hãy thử lại sau ít phút hoặc chọn model "
                        "khác cho lần phân tích mới."
                    ) from error
                time.sleep(_CHAT_RETRY_DELAYS_SECONDS[attempt])
            except APIStatusError as error:
                translated = translate_llm_api_error(
                    error, self.model_name, provider=self.provider
                )
                if translated is not None:
                    raise translated from error
                if error.status_code not in {500, 502, 503, 504}:
                    raise
                if attempt == len(_CHAT_RETRY_DELAYS_SECONDS):
                    raise RuntimeError(
                        f"Model gateway đang quá tải ({error.status_code}) khi {operation_name}, sau "
                        "vài lần thử lại. Hãy thử lại sau ít phút hoặc chọn model "
                        "khác cho lần phân tích mới."
                    ) from error
                time.sleep(_CHAT_RETRY_DELAYS_SECONDS[attempt])
            except APIConnectionError as error:
                if self.provider == "ollama":
                    raise RuntimeError(
                        f"Lỗi kết nối Ollama Local: Không thể kết nối tới dịch vụ Ollama tại '{self.base_url}'. "
                        "Máy hiện chưa cài đặt hoặc chưa bật Ollama ('ollama serve'). "
                        "Hãy khởi động Ollama trên máy hoặc chuyển sang Online Provider."
                    ) from error
                if attempt == len(_CHAT_RETRY_DELAYS_SECONDS):
                    raise RuntimeError(
                        f"Không thể kết nối tới model gateway ({self.base_url or self.provider}) khi {operation_name}. "
                        "Vui lòng kiểm tra kết nối mạng hoặc địa chỉ endpoint trong .env."
                    ) from error
                time.sleep(_CHAT_RETRY_DELAYS_SECONDS[attempt])
        raise RuntimeError(f"Không thể {operation_name} qua Gemini.")

    def _openai_chat_extra_kwargs(
        self,
        temperature: float,
        max_tokens: int | None = None,
    ) -> dict[str, object]:
        kwargs: dict[str, object] = {}
        if self.provider == "ollama":
            num_predict = max_tokens or 750
            kwargs["max_tokens"] = num_predict
            kwargs["stop"] = ["<|im_end|>", "<|endoftext|>"]
            kwargs["extra_body"] = {
                "options": {
                    "num_ctx": 4096,
                    "num_predict": num_predict,
                    "repeat_penalty": 1.18,
                }
            }
        elif max_tokens is not None:
            kwargs["max_tokens"] = max_tokens

        model_lower = self.model_name.casefold()
        if not (
            self.provider == "openai_stu"
            and model_lower.startswith(("gpt-5", "gpt-6", "codex", "o1", "o3"))
        ):
            kwargs["temperature"] = temperature
        return kwargs

    def _build_ollama_compact_context(
        self,
        document: ParsedDocument,
        references: tuple[ResolvedReference, ...],
    ) -> str:
        """Thu gọn ngữ cảnh tham chiếu bằng RAG cho model Ollama chạy CPU cục bộ."""
        trimmed_doc_content = document.content[:6000]
        compact_doc = ParsedDocument(
            source_name=document.source_name,
            content=trimmed_doc_content,
            title=document.title,
            sections=document.sections,
            tables=document.tables,
            references=document.references,
        )
        if not references:
            return build_document_context(compact_doc, ())
        query_seed = f"{document.title or ''} {document.source_name}"
        rag_hits = search_internal_documents(
            query_seed,
            references,
            max_results=2,
            mode=self.rag_mode,
            workspace_tag=self.workspace_tag,
        ).get("matches", [])
        compact_refs: list[ResolvedReference] = []
        if isinstance(rag_hits, list):
            for idx, hit in enumerate(rag_hits):
                if isinstance(hit, dict):
                    excerpt = str(hit.get("excerpt", ""))[:450]
                    compact_refs.append(
                        ResolvedReference(
                            label="Tài liệu tham chiếu",
                            name=str(hit.get("source", f"ref_{idx}.md")),
                            content=f"## {hit.get('section', '')}\n{excerpt}",
                            source_path=str(hit.get("source", f"ref_{idx}.md")),
                        )
                    )
        return build_document_context(compact_doc, tuple(compact_refs))

    def generate(
        self,
        role: str,
        document: ParsedDocument,
        references: tuple[ResolvedReference, ...],
    ) -> str:
        print(
            f"\n[SCAN-DOC] [GENERATE] Đang tạo phân tích cho vai trò '{role}' ({document.source_name})...",
            flush=True,
        )
        if self.hf_client is not None:
            hf_client = self.hf_client
            response = self._call_with_retry(
                lambda: hf_client.chat.completions.create(
                    model=self.model_name,
                    messages=[
                        {"role": "system", "content": build_role_instruction(role)},
                        {
                            "role": "user",
                            "content": build_document_context(document, references),
                        },
                    ],
                    temperature=0.2,
                ),
                "tạo phân tích",
            )
            usage = getattr(response, "usage", None)
            p_tokens = getattr(usage, "prompt_tokens", 0) or 0
            c_tokens = getattr(usage, "completion_tokens", 0) or 0
            t_tokens = getattr(usage, "total_tokens", 0) or 0
            response_text = (response.choices[0].message.content or "").strip()
        elif self.openai_client is not None:
            openai_client = self.openai_client
            extra_kwargs = self._openai_chat_extra_kwargs(0.2)
            doc_context = (
                self._build_ollama_compact_context(document, references)
                + f"\n\nHãy tạo bản phân tích ngắn gọn, đúng cấu trúc cho vai trò '{role}' dựa trên tài liệu trên (không chép lại nguyên văn tài liệu gốc)."
                if self.provider == "ollama"
                else build_document_context(document, references)
            )
            response = self._call_with_retry(
                lambda: openai_client.chat.completions.create(
                    model=self.model_name,
                    messages=[
                        {"role": "system", "content": build_role_instruction(role)},
                        {
                            "role": "user",
                            "content": doc_context,
                        },
                    ],
                    **extra_kwargs,
                ),
                "tạo phân tích",
            )
            usage = getattr(response, "usage", None)
            p_tokens = getattr(usage, "prompt_tokens", 0) or 0
            c_tokens = getattr(usage, "completion_tokens", 0) or 0
            t_tokens = getattr(usage, "total_tokens", 0) or 0
            response_text = (response.choices[0].message.content or "").strip()
        else:
            response = self._call_with_retry(
                lambda: self.client.models.generate_content(
                    model=self.model_name,
                    contents=build_document_context(document, references),
                    config=types.GenerateContentConfig(
                        system_instruction=build_role_instruction(role),
                        temperature=0.2,
                    ),
                ),
                "tạo phân tích",
            )
            um = getattr(response, "usage_metadata", None)
            p_tokens = getattr(um, "prompt_token_count", 0) or 0
            c_tokens = getattr(um, "candidates_token_count", 0) or 0
            t_tokens = getattr(um, "total_token_count", 0) or 0
            response_text = (response.text or "").strip()

        self.last_token_usage = {
            "prompt_tokens": p_tokens,
            "candidates_tokens": c_tokens,
            "total_tokens": t_tokens,
        }
        print(
            f"[SCAN-DOC] [GENERATE-DONE] Hoàn tất vai trò '{role}' | Tokens: input={p_tokens}, output={c_tokens}, total={t_tokens}",
            flush=True,
        )
        if not response_text:
            raise RuntimeError(f"Gemini không trả nội dung cho vai trò {role}.")
        return response_text

    def answer_question(
        self,
        question: str,
        role: str,
        role_analysis: str,
        references: tuple[ResolvedReference, ...],
        history: Sequence[tuple[str, str]] = (),
    ) -> ChatDecision:
        print(f"\n[SCAN-DOC] [CHAT] Hỏi vai trò '{role}': \"{question}\"", flush=True)
        if role not in OUTPUT_FILENAMES:
            raise ValueError(f"Vai trò không được hỗ trợ: {role}")
        generated_output_name = OUTPUT_FILENAMES[role]
        search_references = references + (
            ResolvedReference(
                label=GENERATED_OUTPUT_LABEL,
                name=generated_output_name,
                content=role_analysis,
                source_path=f"generated_outputs/{generated_output_name}",
            ),
        )
        test_case_summary = search_internal_documents(
            "",
            search_references,
        ).get("test_case_summary")
        if not isinstance(test_case_summary, dict):
            test_case_summary = None
        chat_instruction = build_chat_instruction(
            role,
            role_analysis,
            tuple(reference.name for reference in search_references),
            tuple(
                reference.name
                for reference in references
                if reference.label == CONVERSATION_LOG_LABEL
            ),
            search_references,
            test_case_summary,
        )
        if self.openai_client is not None or self.hf_client is not None:
            return self._answer_question_openai(
                question=question,
                role=role,
                chat_instruction=chat_instruction,
                search_references=search_references,
                test_case_summary=test_case_summary,
                history=history,
            )

        config = types.GenerateContentConfig(
            system_instruction=chat_instruction,
            temperature=0.2,
            tools=[_SEARCH_TOOL],
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(mode="AUTO")
            ),
            response_mime_type="application/json",
            response_schema=_CHAT_RESPONSE_SCHEMA,
        )
        chat = self.client.chats.create(
            model=self.model_name,
            config=config,
            history=_history_contents(history[-MAX_CHAT_HISTORY_MESSAGES:]),
        )
        total_prompt_tokens = 0
        total_candidates_tokens = 0
        total_tokens = 0

        def _track_tokens(resp):
            nonlocal total_prompt_tokens, total_candidates_tokens, total_tokens
            um = getattr(resp, "usage_metadata", None)
            if um:
                total_prompt_tokens += getattr(um, "prompt_token_count", 0) or 0
                total_candidates_tokens += getattr(um, "candidates_token_count", 0) or 0
                total_tokens += getattr(um, "total_token_count", 0) or 0

        response = self._call_with_retry(
            lambda: chat.send_message(question),
            "trả lời câu hỏi",
        )
        _track_tokens(response)
        if (
            role == "tester"
            and test_case_summary
            and _is_abnormal_count_question(question)
        ):
            print(
                f"[SCAN-DOC] [CHAT-RESULT] Đếm test case abnormal | Tokens: input={total_prompt_tokens}, output={total_candidates_tokens}",
                flush=True,
            )
            return _abnormal_count_decision(
                test_case_summary,
                prompt_tokens=total_prompt_tokens,
                candidates_tokens=total_candidates_tokens,
                total_tokens=total_tokens,
            )

        function_call_rounds = 0
        while True:
            function_call = _find_function_call(response)
            if function_call is None:
                break
            if function_call_rounds >= 3:
                print(
                    "[SCAN-DOC] [CHAT-RESULT] Vượt quá số vòng function calling -> unanswerable",
                    flush=True,
                )
                return ChatDecision(
                    answerable=False,
                    answer="",
                    sources=(),
                    prompt_tokens=total_prompt_tokens,
                    candidates_tokens=total_candidates_tokens,
                    total_tokens=total_tokens,
                )
            function_call_rounds += 1
            if function_call.name != "search_internal_docs":
                raise RuntimeError(
                    f"Gemini yêu cầu function không được hỗ trợ: "
                    f"{function_call.name}"
                )
            arguments = dict(function_call.args or {})
            query = arguments.get("query")
            if not isinstance(query, str) or not query.strip():
                raise ValueError("Function search_internal_docs thiếu query hợp lệ.")
            print(f"[SCAN-DOC] [TOOL] Gọi search_internal_docs(query='{query}', mode='{self.rag_mode}')", flush=True)
            search_result = search_internal_documents(
                query,
                search_references,
                mode=self.rag_mode,
                workspace_tag=self.workspace_tag,
            )
            match_count = len(search_result.get("matches", []))
            print(f"[SCAN-DOC] [TOOL] Tìm thấy {match_count} đoạn nguồn liên quan", flush=True)
            response = self._call_with_retry(
                lambda: chat.send_message(
                    types.Part.from_function_response(
                        name=function_call.name,
                        response=search_result,
                    )
                ),
                "hoàn tất câu trả lời",
            )
            _track_tokens(response)

        decision = _parse_chat_decision(
            response.text,
            prompt_tokens=total_prompt_tokens,
            candidates_tokens=total_candidates_tokens,
            total_tokens=total_tokens,
        )
        _validate_decision_sources(decision, search_references)
        print(
            f"[SCAN-DOC] [CHAT-RESULT] answerable={decision.answerable} | nguồn={decision.sources} | "
            f"Tokens(input={decision.prompt_tokens}, output={decision.candidates_tokens}, total={decision.total_tokens})",
            flush=True,
        )
        return decision

    def _answer_question_openai(
        self,
        question: str,
        role: str,
        chat_instruction: str,
        search_references: tuple[ResolvedReference, ...],
        test_case_summary: dict[str, str] | None,
        history: Sequence[tuple[str, str]],
    ) -> ChatDecision:
        chat_client = self.openai_client or self.hf_client
        assert chat_client is not None
        openai_client = chat_client
        json_instruction = (
            f"{chat_instruction}\n\n"
            "Bắt buộc trả về JSON hợp lệ với đúng 3 trường: "
            '`answerable` (boolean), `answer` (string), `sources` (mảng string).'
        )
        messages: list[dict] = [{"role": "system", "content": json_instruction}]
        for item_role, text in history[-MAX_CHAT_HISTORY_MESSAGES:]:
            messages.append(
                {
                    "role": "user" if item_role == "user" else "assistant",
                    "content": text,
                }
            )
        # Azure Responses API (GPT-6 / GPT-5 qua LiteLLM) tách system thành instructions
        # và chỉ kiểm tra từ khóa 'json' bên trong input (user/assistant messages).
        user_prompt = f"{question}\n\n(Trả lời theo đúng định dạng JSON đã quy định.)"
        messages.append({"role": "user", "content": user_prompt})

        total_prompt_tokens = 0
        total_candidates_tokens = 0
        total_tokens = 0

        def _track_openai_tokens(resp) -> None:
            nonlocal total_prompt_tokens, total_candidates_tokens, total_tokens
            usage = getattr(resp, "usage", None)
            if usage:
                total_prompt_tokens += getattr(usage, "prompt_tokens", 0) or 0
                total_candidates_tokens += getattr(usage, "completion_tokens", 0) or 0
                total_tokens += getattr(usage, "total_tokens", 0) or 0

        chat_kwargs = self._openai_chat_extra_kwargs(0.2, max_tokens=512 if self.provider == "ollama" else None)
        if self.provider == "ollama":
            if (
                role == "tester"
                and test_case_summary
                and _is_abnormal_count_question(question)
            ):
                return _abnormal_count_decision(test_case_summary)

            pre_search = search_internal_documents(
                question,
                search_references,
                mode=self.rag_mode,
                workspace_tag=self.workspace_tag,
            )
            matches = pre_search.get("matches", [])
            if not isinstance(matches, list) or not matches:
                return ChatDecision(answerable=False, answer="", sources=())

            excerpts_text = "\n\n".join(
                f"[{item['source']}#{item['section']}]\n{item['excerpt']}"
                for item in matches[:4]
                if isinstance(item, dict)
            )
            verified_sources = tuple(
                f"{item['source']}#{item['section']}"
                for item in matches[:2]
                if isinstance(item, dict) and item.get("source")
            )
            ollama_messages = [
                {
                    "role": "system",
                    "content": (
                        "Bạn là trợ lý phân tích tài liệu kỹ thuật. Chỉ trả lời ngắn gọn bằng tiếng Việt "
                        "dựa trên [ĐOẠN TRÍCH NGUỒN] bên dưới. Trả về JSON hợp lệ với 3 khóa: "
                        '{"answerable": true/false, "answer": "...", "sources": ["ten_file.md#Muc"]}. '
                        "Nếu đoạn trích không chứa câu trả lời cho câu hỏi, bắt buộc trả về "
                        '{"answerable": false, "answer": "", "sources": []}.'
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"[ĐOẠN TRÍCH NGUỒN]\n{excerpts_text}\n\n"
                        f"[CÂU HỎI]: {question}\n"
                        "(Trả lời đúng định dạng JSON.)"
                    ),
                },
            ]
            response = self._call_with_retry(
                lambda: openai_client.chat.completions.create(
                    model=self.model_name,
                    messages=ollama_messages,
                    response_format={"type": "json_object"},
                    **chat_kwargs,
                ),
                "trả lời câu hỏi (Ollama)",
            )
            _track_openai_tokens(response)
            raw_content = (response.choices[0].message.content or "").strip()
            try:
                payload = json.loads(raw_content)
            except json.JSONDecodeError:
                payload = {"answerable": bool(raw_content), "answer": raw_content, "sources": list(verified_sources)}

            ans_flag = bool(payload.get("answerable")) if isinstance(payload, dict) else False
            ans_text = str(payload.get("answer", "")).strip() if isinstance(payload, dict) else ""
            if not ans_flag or not ans_text:
                return ChatDecision(
                    answerable=False,
                    answer="",
                    sources=(),
                    prompt_tokens=total_prompt_tokens,
                    candidates_tokens=total_candidates_tokens,
                    total_tokens=total_tokens,
                )
            raw_sources = payload.get("sources") if isinstance(payload, dict) else None
            valid_candidates: list[str] = []
            if isinstance(raw_sources, list):
                for s in raw_sources:
                    if isinstance(s, str) and s.strip():
                        valid_candidates.append(s.strip())
            candidate_decision = ChatDecision(
                answerable=True,
                answer=ans_text,
                sources=tuple(valid_candidates) or verified_sources,
                prompt_tokens=total_prompt_tokens,
                candidates_tokens=total_candidates_tokens,
                total_tokens=total_tokens,
            )
            try:
                _validate_decision_sources(candidate_decision, search_references)
                return candidate_decision
            except RuntimeError:
                return ChatDecision(
                    answerable=True,
                    answer=ans_text,
                    sources=verified_sources,
                    prompt_tokens=total_prompt_tokens,
                    candidates_tokens=total_candidates_tokens,
                    total_tokens=total_tokens,
                )

        response = self._call_with_retry(
            lambda: openai_client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                tools=[_OPENAI_SEARCH_TOOL],
                tool_choice="auto",
                response_format={"type": "json_object"},
                **chat_kwargs,
            ),
            "trả lời câu hỏi",
        )
        _track_openai_tokens(response)
        if (
            role == "tester"
            and test_case_summary
            and _is_abnormal_count_question(question)
        ):
            return _abnormal_count_decision(
                test_case_summary,
                prompt_tokens=total_prompt_tokens,
                candidates_tokens=total_candidates_tokens,
                total_tokens=total_tokens,
            )

        function_call_rounds = 0
        while True:
            message = response.choices[0].message
            tool_calls = getattr(message, "tool_calls", None) or []
            if not tool_calls:
                break
            if function_call_rounds >= 3:
                return ChatDecision(
                    answerable=False,
                    answer="",
                    sources=(),
                    prompt_tokens=total_prompt_tokens,
                    candidates_tokens=total_candidates_tokens,
                    total_tokens=total_tokens,
                )
            function_call_rounds += 1
            messages.append(message.model_dump(exclude_none=True))
            for tool_call in tool_calls:
                if tool_call.function.name != "search_internal_docs":
                    raise RuntimeError(
                        f"Gemini yêu cầu function không được hỗ trợ: "
                        f"{tool_call.function.name}"
                    )
                try:
                    arguments = json.loads(tool_call.function.arguments or "{}")
                except json.JSONDecodeError as error:
                    raise ValueError(
                        "Function search_internal_docs nhận arguments không phải JSON."
                    ) from error
                query = arguments.get("query")
                if not isinstance(query, str) or not query.strip():
                    raise ValueError(
                        "Function search_internal_docs thiếu query hợp lệ."
                    )
                print(
                    f"[SCAN-DOC] [TOOL] Gọi search_internal_docs(query='{query}', mode='{self.rag_mode}')",
                    flush=True,
                )
                search_result = search_internal_documents(
                    query,
                    search_references,
                    mode=self.rag_mode,
                    workspace_tag=self.workspace_tag,
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(search_result, ensure_ascii=False),
                    }
                )
            response = self._call_with_retry(
                lambda: openai_client.chat.completions.create(
                    model=self.model_name,
                    messages=messages,
                    tools=[_OPENAI_SEARCH_TOOL],
                    tool_choice="auto",
                    response_format={"type": "json_object"},
                    **chat_kwargs,
                ),
                "hoàn tất câu trả lời",
            )
            _track_openai_tokens(response)

        decision = _parse_chat_decision(
            response.choices[0].message.content,
            prompt_tokens=total_prompt_tokens,
            candidates_tokens=total_candidates_tokens,
            total_tokens=total_tokens,
        )
        _validate_decision_sources(decision, search_references)
        print(
            f"[SCAN-DOC] [CHAT-RESULT] answerable={decision.answerable} | nguồn={decision.sources} | "
            f"Tokens(input={decision.prompt_tokens}, output={decision.candidates_tokens}, total={decision.total_tokens})",
            flush=True,
        )
        return decision

    def research_question(self, question: str) -> str:
        chat_client = self.openai_client or self.hf_client
        if chat_client is not None:
            research_kwargs = (
                self._openai_chat_extra_kwargs(0.4)
                if self.openai_client is not None
                else {"temperature": 0.4}
            )
            response = self._call_with_retry(
                lambda: chat_client.chat.completions.create(
                    model=self.model_name,
                    messages=[
                        {"role": "system", "content": build_research_instruction()},
                        {"role": "user", "content": question},
                    ],
                    **research_kwargs,
                ),
                "tìm gợi ý nghiên cứu",
            )
            content = (response.choices[0].message.content or "").strip()
            if not content:
                raise RuntimeError("Gemini không trả gợi ý nghiên cứu.")
            return content

        response = self._call_with_retry(
            lambda: self.client.models.generate_content(
                model=self.model_name,
                contents=question,
                config=types.GenerateContentConfig(
                    system_instruction=build_research_instruction(),
                    temperature=0.4,
                ),
            ),
            "tìm gợi ý nghiên cứu",
        )
        if not response.text or not response.text.strip():
            raise RuntimeError("Gemini không trả gợi ý nghiên cứu.")
        return response.text.strip()


def _validate_decision_sources(
    decision: ChatDecision,
    search_references: tuple[ResolvedReference, ...],
) -> None:
    if not decision.answerable:
        return
    if not decision.sources:
        raise RuntimeError(
            "Gemini trả lời nhưng không cung cấp nguồn để kiểm chứng."
        )
    allowed_names = {
        reference.name.casefold() for reference in search_references
    } | {name.casefold() for name in OUTPUT_FILENAMES.values()}
    allowed_paths = {
        reference.source_path.casefold() for reference in search_references
    }
    for source in decision.sources:
        source_name = source.strip("`").split("#", maxsplit=1)[0]
        normalized_source = source_name.replace("\\", "/").casefold()
        source_basename = normalized_source.rsplit("/", maxsplit=1)[-1]
        if (
            normalized_source not in allowed_paths
            and source_basename not in allowed_names
        ):
            raise RuntimeError(
                f"Gemini trích dẫn nguồn không có trong repository: {source}"
            )


def _is_abnormal_count_question(question: str) -> bool:
    normalized_question = question.casefold()
    asks_for_count = any(term in normalized_question for term in _COUNT_TERMS)
    asks_about_abnormal = any(
        term in normalized_question for term in _ABNORMAL_TERMS
    )
    return asks_for_count and asks_about_abnormal
