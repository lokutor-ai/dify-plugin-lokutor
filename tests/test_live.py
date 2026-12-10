"""Live round trip against the real API; runs only when the LOKUTOR_API_KEY environment variable holds a key (two billable requests)."""
import io
import os

import pytest

from tests.test_models import audio, stt, tts

pytestmark = pytest.mark.skipif(not os.environ.get("LOKUTOR_API_KEY"), reason="no key")


def test_round_trip():
    creds = {"api_key": os.environ["LOKUTOR_API_KEY"], "language": "en"}
    mp3 = audio(tts().invoke("tts-1", "t", creds, "Hello there.", "F1"))
    assert mp3[:3] == b"ID3" or (mp3[0] == 0xFF and mp3[1] & 0xE0 == 0xE0)
    text = stt().invoke("whisper-1", creds, io.BytesIO(mp3))
    print("transcript:", text)
    assert "hello" in text.lower()
