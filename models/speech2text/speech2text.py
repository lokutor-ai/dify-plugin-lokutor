import io
import wave
from typing import IO

from dify_plugin import Speech2TextModel
from dify_plugin.errors.model import (
    CredentialsValidateFailedError,
    InvokeBadRequestError,
    InvokeError,
)

from ..common import (
    MAX_UPLOAD_BYTES,
    audio_file_name,
    auth_headers,
    base_url,
    common_invoke_error_mapping,
    language_of,
    post,
    raise_for_response,
)


class LokutorSpeech2TextModel(Speech2TextModel):
    def _invoke(
        self,
        model: str,
        credentials: dict,
        file: IO[bytes],
        user: str | None = None,
    ) -> str:
        text = self._transcribe(model, credentials, file)
        return text

    def _transcribe(self, model: str, credentials: dict, file: IO[bytes]) -> str:
        """One POST /audio/transcriptions request (multipart, OpenAI's fields); answers {"text": ...}."""
        data = file.read()
        if not data:
            raise InvokeBadRequestError("The audio file is empty")
        if len(data) > MAX_UPLOAD_BYTES:
            raise InvokeBadRequestError("Lokutor transcribes files of up to 25 MB")
        name, mime = audio_file_name(data)
        form = {"model": model}
        language = language_of(credentials)
        if language:
            form["language"] = language
        resp = post(
            f"{base_url(credentials)}/audio/transcriptions",
            headers=auth_headers(credentials),
            data=form,
            files={"file": (name, data, mime)},
        )
        raise_for_response(resp)
        try:
            return resp.json()["text"]
        except (ValueError, KeyError, TypeError) as e:
            raise InvokeBadRequestError("Unexpected answer from the Lokutor transcription API") from e

    def validate_credentials(self, model: str, credentials: dict) -> None:
        # Half a second of silence: proves the key and the endpoint without a real recording.
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b"\x00\x00" * 8000)
        buf.seek(0)
        try:
            self._transcribe(model, credentials, buf)
        except Exception as ex:
            raise CredentialsValidateFailedError(str(ex)) from ex

    @property
    def _invoke_error_mapping(self) -> dict[type[InvokeError], list[type[Exception]]]:
        return common_invoke_error_mapping()
