"""Shared helpers for Lokutor's OpenAI-compatible audio API: credentials, HTTP errors, text and audio handling."""

import io
import wave
from collections.abc import Mapping

import requests

from dify_plugin.errors.model import (
    InvokeAuthorizationError,
    InvokeBadRequestError,
    InvokeConnectionError,
    InvokeError,
    InvokeRateLimitError,
    InvokeServerUnavailableError,
)

DEFAULT_BASE_URL = "https://api.lokutor.com/v1"
TIMEOUT = (10, 120)  # connect, read (seconds)
CHAR_LIMIT = 5000  # characters per POST /audio/speech request
MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # POST /audio/transcriptions file limit


def base_url(credentials: Mapping) -> str:
    return (credentials.get("base_url") or DEFAULT_BASE_URL).strip().rstrip("/")


def auth_headers(credentials: Mapping) -> dict:
    key = credentials.get("api_key")
    if not key:
        raise InvokeAuthorizationError("A Lokutor API key is required")
    return {"Authorization": f"Bearer {key}"}


def language_of(credentials: Mapping) -> str | None:
    """The configured language code, or None to let Lokutor decide."""
    lang = (credentials.get("language") or "").strip()
    return None if lang in ("", "auto") else lang


def raise_for_response(resp: requests.Response) -> None:
    """Turn a non-200 Lokutor answer into the matching Dify error."""
    if resp.status_code == 200:
        return
    detail = (resp.text or "")[:500]
    code = resp.status_code
    if code in (401, 403):
        raise InvokeAuthorizationError(detail)
    if code == 429:
        raise InvokeRateLimitError(detail)
    if code == 402:
        raise InvokeBadRequestError(f"Lokutor balance or limit: {detail}")
    if code >= 500:
        raise InvokeServerUnavailableError(detail)
    raise InvokeBadRequestError(detail)


def post(url: str, **kwargs) -> requests.Response:
    try:
        return requests.post(url, timeout=TIMEOUT, **kwargs)
    except requests.exceptions.RequestException as e:
        raise InvokeConnectionError(f"Could not reach Lokutor: {type(e).__name__}") from e


def common_invoke_error_mapping() -> dict[type[InvokeError], list[type[Exception]]]:
    return {
        InvokeConnectionError: [
            InvokeConnectionError,
            requests.exceptions.ConnectionError,
            requests.exceptions.Timeout,
        ],
        InvokeServerUnavailableError: [InvokeServerUnavailableError],
        InvokeRateLimitError: [InvokeRateLimitError],
        InvokeAuthorizationError: [InvokeAuthorizationError],
        InvokeBadRequestError: [InvokeBadRequestError, ValueError, KeyError],
    }


def split_text(pieces: list[str], limit: int = CHAR_LIMIT) -> list[str]:
    """Cut the sentence groups from TTSModel._split_text_into_sentences so none exceeds `limit`.

    A group still over the limit (one very long sentence) is cut at the last space inside the limit,
    or at the limit itself when there is none.
    """
    out: list[str] = []
    for piece in pieces:
        rest = piece.strip()
        while len(rest) > limit:
            cut = rest.rfind(" ", 0, limit + 1)
            if cut <= 0:
                cut = limit
            out.append(rest[:cut].strip())
            rest = rest[cut:].strip()
        if rest:
            out.append(rest)
    return [p for p in out if p]


def merge_wavs(parts: list[bytes]) -> bytes:
    """Join WAV files with the same format into one WAV file."""
    if len(parts) == 1:
        return parts[0]
    out = io.BytesIO()
    writer: wave.Wave_write | None = None
    for part in parts:
        with wave.open(io.BytesIO(part), "rb") as r:
            if writer is None:
                writer = wave.open(out, "wb")
                writer.setparams(r.getparams())
            writer.writeframes(r.readframes(r.getnframes()))
    if writer is None:
        raise InvokeBadRequestError("No audio was produced")
    writer.close()
    return out.getvalue()


def audio_file_name(data: bytes) -> tuple[str, str]:
    """A file name and MIME type for an upload, from its first bytes (Lokutor decodes by content)."""
    head = data[:16]
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "audio.wav", "audio/wav"
    if head[:4] == b"OggS":
        return "audio.ogg", "audio/ogg"
    if head[:4] == b"\x1aE\xdf\xa3":
        return "audio.webm", "audio/webm"
    if head[4:8] == b"ftyp":
        return "audio.m4a", "audio/mp4"
    if head[:3] == b"ID3" or (len(head) >= 2 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0):
        return "audio.mp3", "audio/mpeg"
    return "audio", "application/octet-stream"

