"""Enriched text embeddings, token cost estimation, and cosine similarity utilities."""

from __future__ import annotations

import hashlib
import os
import re
from collections.abc import Sequence

import numpy as np

try:
    from scipy.spatial import distance as scipy_distance
except ImportError:  # pragma: no cover
    scipy_distance = None  # type: ignore[assignment]

try:
    import tiktoken
except ImportError:  # pragma: no cover
    tiktoken = None  # type: ignore[assignment]

DEFAULT_EMBEDDING_DIM = 384
EMBEDDING_COST_PER_1K_TOKENS_USD = 0.00002

_WORD_RE = re.compile(r"[^\W_]{2,}", re.UNICODE)

# Nhóm từ đồng nghĩa Việt - Anh chuyên ngành phần mềm giúp tăng độ nhạy ngữ nghĩa cục bộ
_SEMANTIC_CONCEPT_CLUSTERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "concept_account_lock",
        (
            "khóa",
            "tạm khóa",
            "tạm ngưng",
            "vô hiệu",
            "lock",
            "locked",
            "lockout",
            "block",
            "blocked",
            "suspend",
            "nick",
            "tài khoản",
            "account",
        ),
    ),
    (
        "concept_auth_password",
        (
            "mật khẩu",
            "password",
            "pass",
            "pwd",
            "xác thực",
            "đăng nhập",
            "login",
            "signin",
            "sign-in",
            "auth",
            "sai mật khẩu",
            "thất bại",
            "failed",
        ),
    ),
    (
        "concept_register_otp",
        (
            "đăng ký",
            "register",
            "signup",
            "otp",
            "xác minh",
            "verify",
            "quên mật khẩu",
            "forgot",
            "reset",
        ),
    ),
    (
        "concept_privacy_profile",
        (
            "riêng tư",
            "private",
            "privacy",
            "hồ sơ",
            "profile",
            "bạn bè",
            "friend",
            "friends",
            "công khai",
            "public",
            "ẩn",
            "hiển thị",
        ),
    ),
    (
        "concept_rate_limit_security",
        (
            "giới hạn",
            "rate",
            "limit",
            "ip",
            "jwt",
            "token",
            "session",
            "phiên",
            "bảo mật",
            "security",
        ),
    ),
    (
        "concept_messaging_notification",
        (
            "tin nhắn",
            "nhắn tin",
            "message",
            "messaging",
            "chat",
            "thông báo",
            "notification",
            "push",
        ),
    ),
    (
        "concept_testcase_abnormal",
        (
            "abnormal",
            "bất thường",
            "ngoại lệ",
            "negative",
            "boundary",
            "biên",
            "validation",
            "kiểm thử",
            "testcase",
            "test case",
        ),
    ),
)

_HF_EMBED_CACHE: dict[str, tuple[object, object]] = {}
_VECTOR_CACHE: dict[tuple[str, str], list[float]] = {}


def build_enriched_section_text(
    source_name: str,
    label: str,
    section_title: str,
    content: str,
    role: str | None = None,
    section_path: str | None = None,
) -> str:
    """Tạo Enriched Embedding input bằng cách ghép metadata ngữ cảnh vào nội dung section."""
    role_tag = role or "shared"
    cleaned_content = content.strip()
    hierarchy = section_path or section_title
    return (
        f"Source: {source_name}\n"
        f"Category: {label} | Role: {role_tag}\n"
        f"Section: {hierarchy}\n"
        f"Content: {cleaned_content}"
    )


def estimate_embedding_tokens(
    texts: Sequence[str],
    model_name: str = "text-embedding-3-small",
) -> dict[str, float | int]:
    """Đếm số lượng token và ước lượng chi phí embedding bằng tiktoken."""
    if not texts:
        return {"total_tokens": 0, "estimated_cost_usd": 0.0}
    if tiktoken is not None:
        try:
            enc = tiktoken.encoding_for_model(model_name)
        except KeyError:
            enc = tiktoken.get_encoding("cl100k_base")
        total_tokens = sum(len(enc.encode(text)) for text in texts)
    else:
        total_tokens = sum(max(1, len(text.split())) for text in texts)
    estimated_cost = (total_tokens / 1000.0) * EMBEDDING_COST_PER_1K_TOKENS_USD
    return {
        "total_tokens": total_tokens,
        "estimated_cost_usd": round(estimated_cost, 8),
    }


def _semantic_hash_vector(text: str, dim: int = DEFAULT_EMBEDDING_DIM) -> list[float]:
    """Sinh dense vector ngữ nghĩa đa ngữ Việt-Anh (kết hợp từ đơn, cụm từ, char-3gram & concept clusters)."""
    normalized = text.casefold()
    vec = np.zeros(dim, dtype=np.float32)

    words = _WORD_RE.findall(normalized)
    features: list[tuple[str, float]] = []
    for word in words:
        features.append((f"w:{word}", 1.5))
        if len(word) >= 4:
            for idx in range(len(word) - 2):
                features.append((f"c3:{word[idx : idx + 3]}", 0.35))

    for idx in range(len(words) - 1):
        features.append((f"bg:{words[idx]}_{words[idx + 1]}", 1.8))

    for cluster_id, terms in _SEMANTIC_CONCEPT_CLUSTERS:
        hits = sum(1 for term in terms if term in normalized)
        if hits:
            features.append((f"sem:{cluster_id}", 2.6 * min(hits, 3)))

    if not features:
        features.append(("empty_doc", 1.0))

    for token_key, weight in features:
        digest = hashlib.blake2b(token_key.encode("utf-8"), digest_size=8).digest()
        bucket = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[bucket] += sign * weight

    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return vec.tolist()


def _embed_with_hf_transformers(
    texts: Sequence[str],
    model_name: str,
) -> list[list[float]]:
    import torch
    from transformers import AutoModel, AutoTokenizer

    if model_name not in _HF_EMBED_CACHE:
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        model = AutoModel.from_pretrained(model_name)
        model.eval()
        _HF_EMBED_CACHE[model_name] = (tokenizer, model)

    tokenizer, model = _HF_EMBED_CACHE[model_name]
    encoded = tokenizer(
        list(texts),
        padding=True,
        truncation=True,
        max_length=512,
        return_tensors="pt",
    )
    with torch.no_grad():
        outputs = model(**encoded)
        attention_mask = encoded["attention_mask"].unsqueeze(-1).expand(
            outputs.last_hidden_state.size()
        ).float()
        summed = torch.sum(outputs.last_hidden_state * attention_mask, dim=1)
        counts = torch.clamp(attention_mask.sum(dim=1), min=1e-9)
        pooled = summed / counts
        normalized = torch.nn.functional.normalize(pooled, p=2, dim=1)
    return normalized.cpu().numpy().tolist()


def embed_texts(
    texts: Sequence[str],
    backend: str = "auto",
    dim: int = DEFAULT_EMBEDDING_DIM,
) -> list[list[float]]:
    """Nhúng danh sách văn bản theo batch (hỗ trợ OpenAI API, HuggingFace Transformers và Local Semantic Vector)."""
    if not texts:
        return []

    hf_model = os.getenv("HF_EMBEDDING_MODEL", "").strip()
    openai_embed_key = os.getenv("OPENAI_EMBEDDING_API_KEY", "").strip()
    openai_embed_base = os.getenv("OPENAI_EMBEDDING_BASE_URL", "").strip()
    resolved_backend = backend
    if resolved_backend == "auto":
        if openai_embed_key:
            resolved_backend = "openai"
        elif hf_model:
            resolved_backend = "huggingface"
        else:
            resolved_backend = "local"

    if resolved_backend == "openai" and openai_embed_key:
        from openai import OpenAI

        client_kwargs: dict[str, str] = {"api_key": openai_embed_key}
        if openai_embed_base:
            client_kwargs["base_url"] = openai_embed_base
        client = OpenAI(**client_kwargs)
        embed_model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
        response = client.embeddings.create(model=embed_model, input=list(texts))
        return [item.embedding for item in response.data]

    if resolved_backend == "huggingface" and hf_model:
        return _embed_with_hf_transformers(texts, hf_model)

    results: list[list[float]] = []
    for text in texts:
        cache_key = (f"local:{dim}", text)
        cached = _VECTOR_CACHE.get(cache_key)
        if cached is None:
            cached = _semantic_hash_vector(text, dim=dim)
            if len(_VECTOR_CACHE) < 4096:
                _VECTOR_CACHE[cache_key] = cached
        results.append(cached)
    return results


def embed_text(
    text: str,
    backend: str = "auto",
    dim: int = DEFAULT_EMBEDDING_DIM,
) -> list[float]:
    """Nhúng một chuỗi văn bản đơn lẻ thành vector."""
    if not text or not text.strip():
        raise ValueError("Văn bản cần tạo embedding không được rỗng.")
    return embed_texts([text], backend=backend, dim=dim)[0]


def cosine_distance(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Tính khoảng cách Cosine (0.0 = trùng hướng hoàn toàn; nhỏ hơn = gần nghĩa hơn)."""
    arr_a = np.asarray(vec_a, dtype=np.float64)
    arr_b = np.asarray(vec_b, dtype=np.float64)
    if np.linalg.norm(arr_a) == 0 or np.linalg.norm(arr_b) == 0:
        return 1.0
    if scipy_distance is not None:
        return float(scipy_distance.cosine(arr_a, arr_b))
    sim = float(np.dot(arr_a, arr_b) / (np.linalg.norm(arr_a) * np.linalg.norm(arr_b)))
    return float(1.0 - sim)


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Tính độ tương đồng Cosine (1 - cosine_distance)."""
    return 1.0 - cosine_distance(vec_a, vec_b)
