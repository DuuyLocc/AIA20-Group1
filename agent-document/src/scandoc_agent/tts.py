"""Hugging Face VITS Text-to-Speech (`facebook/mms-tts-vie`) with `.wav` output."""

from __future__ import annotations

import hashlib
import math
import re
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from .config import AGENT_DOCUMENT_DIR

DEFAULT_TTS_MODEL = "facebook/mms-tts-vie"
DEFAULT_SAMPLING_RATE = 16000
DEFAULT_TTS_DIR = AGENT_DOCUMENT_DIR / "data" / "tts_audio"
MAX_TTS_CHARS = 480

_MARKDOWN_CODE_FENCE_RE = re.compile(r"```[\s\S]*?```")
_MARKDOWN_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_MARKDOWN_HEADING_RE = re.compile(r"^#{1,6}\s+", re.MULTILINE)
_MARKDOWN_TABLE_SEP_RE = re.compile(r"^\s*\|?[\s:-]+\|[\s|:-]*$", re.MULTILINE)
_WHITESPACE_RE = re.compile(r"\s+")

_TTS_MODEL_CACHE: dict[str, tuple[Any, Any, int]] = {}


@dataclass(frozen=True)
class TTSResult:
    audio_path: Path
    audio_bytes: bytes
    sampling_rate: int
    engine: str  # "huggingface_vits" | "local_waveform_fallback"
    spoken_text: str


def clean_markdown_for_speech(markdown_text: str, max_chars: int = MAX_TTS_CHARS) -> str:
    """Làm sạch ký tự định dạng Markdown để model TTS đọc tự nhiên, không đọc ký hiệu bảng/code."""
    text = _MARKDOWN_CODE_FENCE_RE.sub(" ", markdown_text or "")
    text = _MARKDOWN_LINK_RE.sub(r"\1", text)
    text = _MARKDOWN_TABLE_SEP_RE.sub(" ", text)
    text = _MARKDOWN_HEADING_RE.sub("", text)

    cleaned_lines: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|") if c.strip()]
            if cells:
                cleaned_lines.append(", ".join(cells[:4]))
            continue
        cleaned_lines.append(stripped)

    joined = ". ".join(cleaned_lines)
    for ch in ("**", "__", "`", "*", ">", "- "):
        joined = joined.replace(ch, " ")
    normalized = _WHITESPACE_RE.sub(" ", joined).strip(" .")
    if len(normalized) > max_chars:
        cutoff = normalized[:max_chars].rsplit(" ", maxsplit=1)[0]
        normalized = f"{cutoff}."
    return normalized


def _load_hf_vits_model(model_name: str = DEFAULT_TTS_MODEL) -> tuple[Any, Any, int] | None:
    if model_name in _TTS_MODEL_CACHE:
        return _TTS_MODEL_CACHE[model_name]
    try:
        from transformers import AutoTokenizer, VitsModel

        tokenizer = AutoTokenizer.from_pretrained(model_name)
        model = VitsModel.from_pretrained(model_name)
        model.eval()
        sampling_rate = int(getattr(model.config, "sampling_rate", DEFAULT_SAMPLING_RATE))
        _TTS_MODEL_CACHE[model_name] = (model, tokenizer, sampling_rate)
        return _TTS_MODEL_CACHE[model_name]
    except Exception:
        return None


def _synthesize_fallback_waveform(
    text: str,
    sampling_rate: int = DEFAULT_SAMPLING_RATE,
) -> np.ndarray:
    """Sinh sóng âm thanh điều chế âm tiết dự phòng khi offline hoặc chưa tải được trọng số VITS."""
    words = text.split()
    duration_sec = max(1.6, min(5.0, 0.24 * max(1, len(words))))
    num_samples = int(sampling_rate * duration_sec)
    t = np.linspace(0.0, duration_sec, num_samples, endpoint=False, dtype=np.float32)

    digest = hashlib.sha256(text.encode("utf-8")).digest()
    base_freq = 165.0 + (digest[0] % 45)
    syllable_rate = max(2.5, min(5.5, len(words) / duration_sec))
    envelope = 0.5 * (1.0 - np.cos(2.0 * math.pi * syllable_rate * t))
    fade_samples = min(int(0.08 * sampling_rate), num_samples // 4)
    if fade_samples > 0:
        envelope[:fade_samples] *= np.linspace(0.0, 1.0, fade_samples, dtype=np.float32)
        envelope[-fade_samples:] *= np.linspace(1.0, 0.0, fade_samples, dtype=np.float32)

    waveform = (
        0.55 * np.sin(2.0 * math.pi * base_freq * t)
        + 0.25 * np.sin(2.0 * math.pi * (base_freq * 2.0) * t)
        + 0.12 * np.sin(2.0 * math.pi * (base_freq * 3.0) * t)
    ) * envelope
    peak = float(np.max(np.abs(waveform))) or 1.0
    return (waveform / peak * 0.85).astype(np.float32)


def _write_pcm16_wav(file_path: Path, waveform_1d: np.ndarray, sampling_rate: int) -> bytes:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(np.asarray(waveform_1d, dtype=np.float32).squeeze(), -1.0, 1.0)
    if clipped.ndim != 1:
        clipped = clipped.reshape(-1)
    pcm16 = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(file_path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sampling_rate)
        wav_file.writeframes(pcm16.tobytes())
    return file_path.read_bytes()


def synthesize_speech_to_wav(
    text: str,
    output_dir: Path | None = None,
    model_name: str = DEFAULT_TTS_MODEL,
    allow_remote_model: bool = True,
) -> TTSResult:
    """Chuyển văn bản phản hồi thành file `.wav` qua HuggingFace VITS (`facebook/mms-tts-vie`)."""
    spoken_text = clean_markdown_for_speech(text)
    if not spoken_text:
        raise ValueError("Nội dung văn bản rỗng sau khi làm sạch, không thể tạo âm thanh.")

    target_dir = (output_dir or DEFAULT_TTS_DIR).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    text_hash = hashlib.sha256(
        f"{model_name}:{allow_remote_model}:{spoken_text}".encode("utf-8")
    ).hexdigest()[:14]
    wav_path = target_dir / f"tts_{text_hash}.wav"

    engine = "local_waveform_fallback"
    sampling_rate = DEFAULT_SAMPLING_RATE
    waveform_1d: np.ndarray | None = None

    if allow_remote_model:
        loaded = _load_hf_vits_model(model_name=model_name)
        if loaded is not None:
            try:
                import torch

                model, tokenizer, sampling_rate = loaded
                inputs = tokenizer(spoken_text, return_tensors="pt")
                with torch.no_grad():
                    output = model(**inputs).waveform
                # VitsModel trả về tensor 2D (1, num_samples) -> cần .squeeze() về 1D
                waveform_1d = output.squeeze().cpu().numpy().astype(np.float32)
                engine = "huggingface_vits"
            except Exception:
                waveform_1d = None

    if waveform_1d is None:
        waveform_1d = _synthesize_fallback_waveform(
            spoken_text,
            sampling_rate=sampling_rate,
        )

    audio_bytes = _write_pcm16_wav(wav_path, waveform_1d, sampling_rate)
    return TTSResult(
        audio_path=wav_path,
        audio_bytes=audio_bytes,
        sampling_rate=sampling_rate,
        engine=engine,
        spoken_text=spoken_text,
    )
