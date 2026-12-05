import os
from collections import defaultdict, deque
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock

from dotenv import dotenv_values, load_dotenv

DEFAULT_MODELS_CONFIG: dict[str, dict[str, int]] = {
    "gemini-3.5-flash-lite": {"max_rpd": 500, "rpm": 15},
    "gemini-3.1-flash-lite": {"max_rpd": 500, "rpm": 15},
    "gemini-3.8-flash": {"max_rpd": 20, "rpm": 5},
}
MODELS_CONFIG: dict[str, dict[str, int]] = dict(DEFAULT_MODELS_CONFIG)
TOKEN_SUPPORTED_MODELS: set[str] = set()
LAST_MODEL_DISCOVERY_ERROR: str | None = None
_LAST_ENV_SIGNATURE: tuple[int, int] | None = None
DEFAULT_MODEL = "gemini-3.5-flash-lite"
AGENT_DOCUMENT_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = AGENT_DOCUMENT_DIR.parent
ENV_FILE = AGENT_DOCUMENT_DIR / ".env"


class ModelRequestLimiter:
    def __init__(self, models: Mapping[str, Mapping[str, int]]) -> None:
        self._models = models
        self._requests: dict[str, deque[datetime]] = defaultdict(deque)
        self._lock = Lock()

    def reserve(self, model_name: str, now: datetime | None = None) -> None:
        try:
            limits = self._models[model_name]
        except KeyError as error:
            raise ValueError(f"Gemini model không được hỗ trợ: {model_name}") from error

        current_time = now or datetime.now(timezone.utc)
        if current_time.tzinfo is None:
            raise ValueError("Thời gian kiểm tra quota phải có timezone.")

        with self._lock:
            requests = self._requests[model_name]
            day_cutoff = current_time - timedelta(days=1)
            minute_cutoff = current_time - timedelta(minutes=1)
            while requests and requests[0] <= day_cutoff:
                requests.popleft()

            requests_in_minute = sum(
                request_time > minute_cutoff for request_time in requests
            )
            if len(requests) >= limits["max_rpd"]:
                raise RuntimeError(
                    f"Model {model_name} đã đạt giới hạn "
                    f"{limits['max_rpd']} request trong 24 giờ."
                )
            if requests_in_minute >= limits["rpm"]:
                raise RuntimeError(
                    f"Model {model_name} đã đạt giới hạn "
                    f"{limits['rpm']} request trong một phút."
                )
            requests.append(current_time)


MODEL_REQUEST_LIMITER = ModelRequestLimiter(MODELS_CONFIG)


def reserve_model_request(model_name: str) -> None:
    MODEL_REQUEST_LIMITER.reserve(model_name)


def max_files_per_batch(
    model_name: str,
    role_count: int,
    hard_limit: int = 3,
) -> int:
    if role_count < 1:
        raise ValueError("Cần chọn ít nhất một role để tính giới hạn batch.")
    if hard_limit < 1:
        raise ValueError("Giới hạn batch phải lớn hơn 0.")
    try:
        requests_per_minute = MODELS_CONFIG[model_name]["rpm"]
    except KeyError as error:
        raise ValueError(f"Gemini model không được hỗ trợ: {model_name}") from error
    return min(hard_limit, max(1, requests_per_minute // role_count))


def get_base_url() -> str | None:
    load_dotenv(dotenv_path=ENV_FILE)
    base_url = (
        os.getenv("OPENAI_BASE_URL")
        or os.getenv("GEMINI_BASE_URL")
        or ""
    ).strip()
    return base_url or None


def get_api_key(provider: str | None = None) -> str:
    load_dotenv(dotenv_path=ENV_FILE)
    if provider == "openai_stu":
        api_key = (
            os.getenv("OPENAI_API_KEY")
            or os.getenv("STU_API_KEY")
            or os.getenv("GEMINI_API_KEY")
            or ""
        ).strip()
    elif provider == "gemini" or "GEMINI_API_KEY" in os.environ:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
    else:
        api_key = (
            os.getenv("OPENAI_API_KEY")
            or os.getenv("STU_API_KEY")
            or ""
        ).strip()
    if api_key.casefold() in {"", "your_api_key_here", "xxxxx"}:
        key_hint = "OPENAI_API_KEY / STU_API_KEY" if provider == "openai_stu" else "GEMINI_API_KEY"
        raise ValueError(
            f"Chưa cấu hình {key_hint}. Hãy điền key trong "
            f"{ENV_FILE.name} tại thư mục {AGENT_DOCUMENT_DIR}."
        )
    return api_key


def _infer_model_quota(model_name: str) -> dict[str, int]:
    if model_name in DEFAULT_MODELS_CONFIG:
        return dict(DEFAULT_MODELS_CONFIG[model_name])
    name_lower = model_name.lower()
    if "flash-lite" in name_lower:
        return {"max_rpd": 500, "rpm": 15}
    if "flash" in name_lower:
        return {"max_rpd": 200, "rpm": 15}
    if "pro" in name_lower:
        return {"max_rpd": 50, "rpm": 2}
    return {"max_rpd": 50, "rpm": 5}


def _fetch_raw_token_models(
    api_key: str | None = None,
    base_url: str | None = None,
) -> dict[str, dict[str, int]]:
    resolved_base_url = (
        base_url
        if base_url is not None
        else (None if api_key is not None else get_base_url())
    )
    key = api_key or get_api_key("openai_stu" if resolved_base_url else "gemini")
    if resolved_base_url:
        from openai import OpenAI

        openai_client = OpenAI(base_url=resolved_base_url, api_key=key)
        gateway_models: dict[str, dict[str, int]] = {}
        for model in openai_client.models.list():
            model_id = getattr(model, "id", "") or ""
            if model_id:
                gateway_models[model_id] = _infer_model_quota(model_id)
        return gateway_models

    from google import genai

    client = genai.Client(api_key=key)
    gemini_models: dict[str, dict[str, int]] = {}
    for model in client.models.list():
        name = model.name.removeprefix("models/") if model.name else ""
        actions = getattr(model, "supported_actions", []) or []
        if "generateContent" not in actions:
            continue
        if not name.startswith("gemini"):
            continue
        if any(
            sub in name
            for sub in ("-tts", "-image", "-transcribe", "computer-use", "robotics")
        ):
            continue
        gemini_models[name] = _infer_model_quota(name)
    return gemini_models


def fetch_available_models(
    api_key: str | None = None,
    base_url: str | None = None,
) -> dict[str, dict[str, int]]:
    """Lấy danh sách model khả dụng từ Gemini API hoặc OpenAI-compatible gateway."""
    raw_models = _fetch_raw_token_models(api_key=api_key, base_url=base_url)
    resolved_base_url = (
        base_url
        if base_url is not None
        else (None if api_key is not None else get_base_url())
    )
    if resolved_base_url:
        return raw_models or dict(DEFAULT_MODELS_CONFIG)
    models_dict: dict[str, dict[str, int]] = dict(DEFAULT_MODELS_CONFIG)
    models_dict.update(raw_models)
    return models_dict


def update_models_config(api_key: str | None = None) -> dict[str, dict[str, int]]:
    """Cập nhật MODELS_CONFIG và danh sách model được token hiện tại hỗ trợ."""
    global LAST_MODEL_DISCOVERY_ERROR
    try:
        fetched = fetch_available_models(api_key=api_key)
        MODELS_CONFIG.update(DEFAULT_MODELS_CONFIG)
        MODELS_CONFIG.update(fetched)
        if api_key is None:
            raw_supported = _fetch_raw_token_models()
            TOKEN_SUPPORTED_MODELS.clear()
            TOKEN_SUPPORTED_MODELS.update(raw_supported.keys())
            LAST_MODEL_DISCOVERY_ERROR = None
    except Exception as exc:
        if api_key is None:
            TOKEN_SUPPORTED_MODELS.clear()
            LAST_MODEL_DISCOVERY_ERROR = str(exc)
    return MODELS_CONFIG


def sync_env_and_models(force: bool = False) -> bool:
    """Tự động nạp lại .env khi file trên đĩa thay đổi và cập nhật danh sách model của token."""
    global _LAST_ENV_SIGNATURE
    if not ENV_FILE.is_file():
        return False
    stat = ENV_FILE.stat()
    signature = (stat.st_mtime_ns, stat.st_size)
    if not force and _LAST_ENV_SIGNATURE == signature:
        return False

    parsed = dotenv_values(ENV_FILE)
    for env_key in (
        "GEMINI_API_KEY",
        "OPENAI_API_KEY",
        "STU_API_KEY",
        "OPENAI_BASE_URL",
        "GEMINI_BASE_URL",
        "HF_TOKEN",
        "OLLAMA_BASE_URL",
        "OLLAMA_MODEL",
    ):
        if env_key in parsed and parsed[env_key] is not None:
            os.environ[env_key] = parsed[env_key].strip()
        elif env_key in {"OPENAI_BASE_URL", "GEMINI_BASE_URL"} and env_key not in parsed:
            os.environ.pop(env_key, None)

    _LAST_ENV_SIGNATURE = signature
    update_models_config()
    return True


def get_token_supported_models() -> tuple[str, ...]:
    return tuple(sorted(TOKEN_SUPPORTED_MODELS))


def get_last_model_discovery_error() -> str | None:
    return LAST_MODEL_DISCOVERY_ERROR


def is_model_supported_by_token(model_name: str) -> bool:
    if not TOKEN_SUPPORTED_MODELS:
        return True
    return model_name in TOKEN_SUPPORTED_MODELS


def format_unsupported_model_message(
    model_name: str,
    status_code: int | None = None,
) -> str:
    code_label = f" ({status_code})" if status_code else ""
    supported = get_token_supported_models()
    supported_hint = (
        f" Các model hợp lệ được cấp cho token hiện tại: {', '.join(supported)}."
        if supported
        else ""
    )
    return (
        f"Lỗi quyền truy cập Model{code_label}: Token / API key hiện tại không hỗ trợ "
        f"hoặc không được cấp quyền dùng model '{model_name}'.{supported_hint} "
        "Vui lòng chọn lại model hợp lệ."
    )


def format_authentication_error_message(
    raw_error: str = "",
    provider: str = "auto",
) -> str:
    lowered = raw_error.casefold()
    if (
        "litellm virtual key expected" in lowered
        or "expected to start with 'sk-'" in lowered
        or 'expected to start with "sk-"' in lowered
    ):
        return (
            "Lỗi xác thực 401 (Sai định dạng Token cho STU Gateway): "
            "Endpoint OpenAI/STU Gateway yêu cầu LiteLLM Virtual Key bắt đầu bằng 'sk-...'. "
            "Key hiện tại không bắt đầu bằng 'sk-...' — hãy điền đúng Virtual Key 'sk-...' vào file .env, "
            "hoặc chuyển LLM Provider sang 'Google Gemini SDK' nếu bạn đang dùng key của Google."
        )
    if "api_key_invalid" in lowered or provider == "gemini":
        return (
            "Lỗi xác thực API Key: Key hiện tại không hợp lệ cho Google Gemini SDK "
            "(Google AI Studio key thường bắt đầu bằng 'AIza...'). "
            "Nếu bạn đang dùng key 'sk-...' của STU Portal, hãy chọn Provider 'OpenAI SDK (STU Gateway)'; "
            "nếu dùng key Vertex/OAuth ('AQ....'), hãy đổi sang API key chuẩn từ Google AI Studio."
        )
    return (
        "Lỗi xác thực 401: Token / API key hiện tại không hợp lệ, bị từ chối hoặc đã hết hạn. "
        "Vui lòng kiểm tra lại key trong file .env và chọn đúng LLM Provider tương ứng."
    )


def get_default_model() -> str:
    if TOKEN_SUPPORTED_MODELS:
        for model_name in MODELS_CONFIG:
            if model_name in TOKEN_SUPPORTED_MODELS:
                return model_name
    if get_base_url():
        for model_name in MODELS_CONFIG:
            if model_name not in DEFAULT_MODELS_CONFIG:
                return model_name
    return DEFAULT_MODEL


# Tự động nạp danh sách model nếu có thể
try:
    update_models_config()
except Exception:
    pass
