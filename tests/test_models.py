import io
import pathlib
import wave
from unittest.mock import MagicMock, patch

import pytest
import yaml

from dify_plugin.entities.model import AIModelEntity
from dify_plugin.errors.model import (
    CredentialsValidateFailedError,
    InvokeAuthorizationError,
    InvokeBadRequestError,
    InvokeRateLimitError,
    InvokeServerUnavailableError,
)
from models import common
from models.speech2text.speech2text import LokutorSpeech2TextModel
from models.tts.tts import LokutorText2SpeechModel

ROOT = pathlib.Path(__file__).resolve().parent.parent
CREDS = {"api_key": "k", "language": "es"}


def schemas(kind: str) -> list[AIModelEntity]:
    out = []
    for path in sorted((ROOT / "models" / kind).glob("*.yaml")):
        if path.name.startswith("_"):
            continue
        data = yaml.safe_load(path.read_text())
        data.setdefault("fetch_from", "predefined-model")
        out.append(AIModelEntity(**data))
    return out


def tts() -> LokutorText2SpeechModel:
    return LokutorText2SpeechModel(schemas("tts"))


def stt() -> LokutorSpeech2TextModel:
    return LokutorSpeech2TextModel(schemas("speech2text"))


def wav(frames: bytes = b"\x01\x00" * 100, rate: int = 44100) -> bytes:
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(frames)
    return b.getvalue()


MP3 = b"\xff\xfb\x90\x64" + b"\x00" * 60


def response(status=200, content=b"", text="", json=None):
    r = MagicMock()
    r.status_code = status
    r.content = content
    r.text = text
    r.json.return_value = json
    return r


def audio(result) -> bytes:
    return result if isinstance(result, bytes) else b"".join(result)


def test_schemas_load():
    names = {s.model for s in schemas("tts")}
    assert names == {"tts-1", "versa-2.0"}
    voices = tts().get_tts_model_voices("tts-1", CREDS)
    assert [v["value"] for v in voices] == ["F1", "F2", "F3", "F4", "F5", "M1", "M2", "M3", "M4", "M5"]
    assert len(tts().get_tts_model_voices("tts-1", CREDS, language="ru-RU")) == 10
    assert {s.model for s in schemas("speech2text")} == {"whisper-1", "conv-2.0"}


def test_tts1_request_shape():
    with patch("models.common.requests.post", return_value=response(content=MP3)) as p:
        out = audio(tts()._invoke("tts-1", "t", CREDS, "Hola", "M2"))
    assert out == MP3
    args, kw = p.call_args
    assert args[0] == "https://api.lokutor.com/v1/audio/speech"
    assert kw["json"] == {"model": "tts-1", "input": "Hola", "voice": "M2", "response_format": "mp3", "language": "es"}
    assert kw["headers"]["Authorization"] == "Bearer k"
    assert kw["timeout"] == common.TIMEOUT


def test_versa_is_wav_and_unknown_voice_falls_back():
    creds = {"api_key": "k", "language": "auto", "base_url": "http://x/v1/"}
    with patch("models.common.requests.post", return_value=response(content=wav())) as p:
        out = audio(tts()._invoke("versa-2.0", "t", creds, "Hi", "alloy"))
    assert out[:4] == b"RIFF"
    args, kw = p.call_args
    assert args[0] == "http://x/v1/audio/speech"
    assert kw["json"] == {"model": "versa-2.0", "input": "Hi", "voice": "F1", "response_format": "wav"}


def test_long_text_split_on_sentences():
    text = ("Sentence number one. " * 400).strip()  # 8,399 characters
    sent = []

    def fake(url, **kw):
        sent.append(kw["json"]["input"])
        return response(content=MP3)

    with patch("models.common.requests.post", side_effect=fake):
        out = audio(tts()._invoke("tts-1", "t", CREDS, text, "F1"))
    assert len(sent) == 2 and all(len(s) <= 5000 for s in sent)
    assert all(s.endswith(".") for s in sent)
    assert " ".join(sent) == text
    assert out == MP3 * 2


def test_long_wav_is_one_file():
    text = ("Sentence number one. " * 400).strip()
    with patch("models.common.requests.post", return_value=response(content=wav())) as p:
        out = audio(tts()._invoke("versa-2.0", "t", CREDS, text, "F1"))
    with wave.open(io.BytesIO(out)) as r:
        assert r.getnframes() == 100 * p.call_count and p.call_count == 2


def test_split_without_punctuation():
    pieces = common.split_text(["word " * 2000], 5000)
    assert all(len(p) <= 5000 for p in pieces) and " ".join(pieces).split() == ["word"] * 2000
    assert common.split_text(["x" * 12000], 5000) == ["x" * 5000, "x" * 5000, "x" * 2000]


@pytest.mark.parametrize(
    "status,exc",
    [(401, InvokeAuthorizationError), (429, InvokeRateLimitError), (503, InvokeServerUnavailableError),
     (402, InvokeBadRequestError), (400, InvokeBadRequestError)],
)
def test_errors_keep_their_type(status, exc):
    with patch("models.common.requests.post", return_value=response(status=status, text="no")):
        with pytest.raises(exc):
            audio(tts().invoke("tts-1", "t", CREDS, "Hi", "F1"))


def test_empty_text_rejected():
    with pytest.raises(InvokeBadRequestError):
        tts().invoke("tts-1", "t", CREDS, "  ", "F1")


def test_validate_sends_two_characters():
    with patch("models.common.requests.post", return_value=response(content=MP3)) as p:
        tts().validate_credentials("tts-1", CREDS)
    assert p.call_count == 1 and p.call_args.kwargs["json"]["input"] == "Hi"
    with patch("models.common.requests.post", return_value=response(status=401, text="bad key")):
        with pytest.raises(CredentialsValidateFailedError):
            tts().validate_credentials("tts-1", CREDS)


@pytest.mark.parametrize(
    "data,name,mime",
    [(wav(), "audio.wav", "audio/wav"), (b"ID3\x04" + b"\x00" * 20, "audio.mp3", "audio/mpeg"),
     (b"OggS" + b"\x00" * 20, "audio.ogg", "audio/ogg"), (b"\x1aE\xdf\xa3" + b"\x00" * 20, "audio.webm", "audio/webm"),
     (b"\x00\x00\x00\x20ftypM4A " + b"\x00" * 20, "audio.m4a", "audio/mp4")],
)
def test_stt_request_shape(data, name, mime):
    with patch("models.common.requests.post", return_value=response(json={"text": "hola"})) as p:
        assert stt()._invoke("whisper-1", CREDS, io.BytesIO(data)) == "hola"
    args, kw = p.call_args
    assert args[0] == "https://api.lokutor.com/v1/audio/transcriptions"
    assert kw["data"] == {"model": "whisper-1", "language": "es"}
    assert kw["files"]["file"][0] == name and kw["files"]["file"][2] == mime


def test_stt_limits():
    with pytest.raises(InvokeBadRequestError):
        stt()._invoke("whisper-1", CREDS, io.BytesIO(b""))
    with pytest.raises(InvokeBadRequestError):
        stt()._invoke("whisper-1", CREDS, io.BytesIO(b"\x00" * (25 * 1024 * 1024 + 1)))
