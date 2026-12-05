"""LLM Provider abstraction and Online/Offline mode guardrails for ScanDocAgent."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol

import httpx
from dotenv import load_dotenv

from .config import (
    ENV_FILE,
    format_authentication_error_message,
    get_api_key,
    get_base_url,
)
from .context_resolver import ResolvedReference
from .markdown_parser import ParsedDocument

PROVIDER_LABELS: dict[str, str] = {
    "openai_stu": "OpenAI SDK (STU Gateway)",
    "gemini": "Google Gemini SDK",
    "huggingface": "Hugging Face Inference",
    "ollama": "Ollama (Local Offline)",
}

DEFAULT_OLLAMA_BASE_URL = "http://127.0.0.1:11434/v1"
DEFAULT_OLLAMA_MODEL = "qwen2.5-local:latest"
DEFAULT_HF_LLM_MODEL = "Qwen/Qwen2.5-72B-Instruct"


class LLMProvider(Protocol):
    """Giao diện chuẩn hóa cho các backend LLM trong ScanDocAgent."""

    def generate(
        self,
        role: str,
        document: ParsedDocument,
        references: tuple[ResolvedReference, ...],
    ) -> str: ...

    def answer_question(
        self,
        question: str,
        role: str,
        role_analysis: str,
        references: tuple[ResolvedReference, ...],
        history: tuple[tuple[str, str], ...] = (),
    ) -> object: ...

    def research_question(self, question: str) -> str: ...


@dataclass(frozen=True)
class ProviderConnectionConfig:
    provider: str
    backend_kind: str  # "openai_compat" | "gemini" | "huggingface"
    api_key: str
    base_url: str | None
    default_model: str
    online_mode: bool


@dataclass(frozen=True)
class OllamaServiceStatus:
    reachable: bool
    models: tuple[str, ...]
    api_root: str
    error_message: str | None = None


def inspect_ollama_service(
    base_url: str | None = None,
    timeout: float = 0.6,
) -> OllamaServiceStatus:
    """Kiểm tra dịch vụ Ollama cục bộ (cổng 11434) và lấy danh sách model đã tải."""
    load_dotenv(dotenv_path=ENV_FILE)
    raw_url = (
        base_url
        or os.getenv("OLLAMA_BASE_URL", "").strip()
        or DEFAULT_OLLAMA_BASE_URL
    ).rstrip("/")
    api_root = raw_url[:-3] if raw_url.endswith("/v1") else raw_url
    tags_url = f"{api_root}/api/tags"
    try:
        response = httpx.get(tags_url, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
        models = tuple(
            str(item.get("name", "")).strip()
            for item in (payload.get("models") or [])
            if str(item.get("name", "")).strip()
        )
        if not models:
            return OllamaServiceStatus(
                reachable=True,
                models=(),
                api_root=api_root,
                error_message=(
                    f"Dịch vụ Ollama đang chạy tại {api_root} nhưng chưa có model nào được tải. "
                    "Hãy mở terminal chạy lệnh: `ollama pull llama3.2`."
                ),
            )
        return OllamaServiceStatus(
            reachable=True,
            models=models,
            api_root=api_root,
            error_message=None,
        )
    except Exception:
        return OllamaServiceStatus(
            reachable=False,
            models=(),
            api_root=api_root,
            error_message=(
                f"Không phát hiện dịch vụ Ollama Local tại `{api_root}` "
                "(máy chưa cài Ollama hoặc chưa khởi chạy `ollama serve`). "
                "Hãy bật ứng dụng Ollama và tải model (`ollama pull llama3.2`), "
                "hoặc chuyển sang **Online Mode** (`OpenAI SDK (STU Gateway)`)."
            ),
        )


def inspect_provider_readiness(
    provider: str,
    online_mode: bool = True,
    model_name: str | None = None,
) -> tuple[bool, str | None]:
    """Kiểm tra nhanh điều kiện sẵn sàng của Provider & Model trước khi chạy phân tích."""
    normalized = provider.strip().casefold()
    if not online_mode and normalized != "ollama":
        return (
            False,
            f"Đang bật Offline Mode: không được phép gọi cloud provider "
            f"'{PROVIDER_LABELS.get(normalized, provider)}'. "
            "Vui lòng chuyển LLM Provider sang 'Ollama (Local Offline)' hoặc bật lại Online Mode.",
        )

    if normalized == "ollama":
        status = inspect_ollama_service()
        if not status.reachable or not status.models:
            return False, status.error_message
        if model_name and model_name.strip():
            requested = model_name.strip()
            installed_set = {m.casefold() for m in status.models}
            # Chấp nhận khớp có hoặc không kèm ':latest'
            if (
                requested.casefold() not in installed_set
                and f"{requested.casefold()}:latest" not in installed_set
            ):
                return (
                    False,
                    f"Model `{requested}` chưa được tải trong Ollama Local. "
                    f"Các model hiện có trên máy: `{', '.join(status.models)}`. "
                    f"Hãy chọn một model trong danh sách trên hoặc chạy `ollama pull {requested}`.",
                )
        return True, None

    try:
        resolve_provider_connection(provider=normalized, online_mode=online_mode)
    except Exception as exc:
        return False, str(exc)
    return True, None


def detect_default_provider() -> str:
    """Tự động nhận diện provider mặc định khớp với cả base_url và định dạng key trong .env."""
    try:
        key = get_api_key()
    except Exception:
        key = ""
    if get_base_url() and (not key or key.startswith("sk-")):
        return "openai_stu"
    return "gemini"


def resolve_provider_connection(
    provider: str,
    online_mode: bool = True,
    api_key: str | None = None,
    base_url: str | None = None,
) -> ProviderConnectionConfig:
    """Kiểm tra cấu hình provider và áp dụng guardrail Online/Offline rõ ràng."""
    normalized = provider.strip().casefold()
    if normalized not in PROVIDER_LABELS:
        raise ValueError(
            f"LLM Provider không được hỗ trợ: '{provider}'. "
            f"Chỉ hỗ trợ: {', '.join(PROVIDER_LABELS)}."
        )

    if not online_mode and normalized != "ollama":
        raise ValueError(
            f"Đang bật Offline Mode: không được phép gọi cloud provider "
            f"'{PROVIDER_LABELS[normalized]}'. Vui lòng chuyển sang 'Ollama (Local Offline)' "
            "hoặc bật lại Online Mode."
        )

    load_dotenv(dotenv_path=ENV_FILE)

    if normalized == "ollama":
        ollama_url = (
            base_url
            or os.getenv("OLLAMA_BASE_URL", "").strip()
            or DEFAULT_OLLAMA_BASE_URL
        )
        ollama_model = (
            os.getenv("OLLAMA_MODEL", "").strip() or DEFAULT_OLLAMA_MODEL
        )
        return ProviderConnectionConfig(
            provider="ollama",
            backend_kind="openai_compat",
            api_key="ollama",
            base_url=ollama_url,
            default_model=ollama_model,
            online_mode=online_mode,
        )

    if normalized == "openai_stu":
        resolved_url = base_url or get_base_url()
        if not resolved_url:
            raise ValueError(
                "Chưa cấu hình OPENAI_BASE_URL trong .env cho OpenAI SDK (STU Gateway)."
            )
        resolved_key = api_key or get_api_key("openai_stu")
        if not resolved_key.startswith("sk-"):
            raise ValueError(
                format_authentication_error_message(
                    "LiteLLM Virtual Key expected to start with 'sk-'",
                    provider="openai_stu",
                )
            )
        return ProviderConnectionConfig(
            provider="openai_stu",
            backend_kind="openai_compat",
            api_key=resolved_key,
            base_url=resolved_url,
            default_model="Gemini-3.5-Flash",
            online_mode=online_mode,
        )

    if normalized == "huggingface":
        hf_token = (
            api_key
            or os.getenv("HF_TOKEN", "").strip()
            or os.getenv("HUGGINGFACEHUB_API_TOKEN", "").strip()
        )
        if not hf_token:
            raise ValueError(
                "Chưa cấu hình HF_TOKEN trong .env cho Hugging Face Inference Provider."
            )
        hf_model = os.getenv("HF_LLM_MODEL", "").strip() or DEFAULT_HF_LLM_MODEL
        return ProviderConnectionConfig(
            provider="huggingface",
            backend_kind="huggingface",
            api_key=hf_token,
            base_url=None,
            default_model=hf_model,
            online_mode=online_mode,
        )

    # normalized == "gemini"
    resolved_key = api_key or get_api_key("gemini")
    if resolved_key.startswith("sk-"):
        raise ValueError(
            "API key hiện tại có dạng 'sk-...' (OpenAI/STU Virtual Key), "
            "không thể gọi trực tiếp Google Gemini SDK. Hãy chọn provider 'OpenAI SDK (STU Gateway)'."
        )
    return ProviderConnectionConfig(
        provider="gemini",
        backend_kind="gemini",
        api_key=resolved_key,
        base_url=None,
        default_model="gemini-3.5-flash-lite",
        online_mode=online_mode,
    )
