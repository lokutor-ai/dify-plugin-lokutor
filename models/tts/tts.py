from collections.abc import Generator

from dify_plugin import TTSModel
from dify_plugin.errors.model import (
    CredentialsValidateFailedError,
    InvokeBadRequestError,
    InvokeError,
)

from ..common import (
    CHAR_LIMIT,
    auth_headers,
    base_url,
    common_invoke_error_mapping,
    language_of,
    merge_wavs,
    post,
    raise_for_response,
    split_text,
)

# Dify checks the returned bytes against the model's declared audio_type, so each model asks Lokutor
# for exactly that format: tts-1 -> mp3, versa-2.0 -> wav.
FORMATS = {"mp3", "wav"}


class LokutorText2SpeechModel(TTSModel):
    def _invoke(
        self,
        model: str,
        tenant_id: str,
        credentials: dict,
        content_text: str,
        voice: str,
        user: str | None = None,
    ) -> bytes | Generator[bytes, None, None]:
        if not content_text or not content_text.strip():
            raise InvokeBadRequestError("Text-to-speech input must not be empty")
        voice = self._voice(model, credentials, voice)
        audio_format = self._format(model, credentials)
        pieces = self._pieces(model, credentials, content_text)
        if audio_format == "wav":
            # WAV files cannot simply be concatenated: join them into one file.
            parts = [self._speech(model, credentials, p, voice, "wav") for p in pieces]
            return merge_wavs(parts)
        stream = self._stream(model, credentials, pieces, voice, audio_format)
        return stream

    def _stream(
        self, model: str, credentials: dict, pieces: list[str], voice: str, audio_format: str
    ) -> Generator[bytes, None, None]:
        # MP3 frames concatenate: the first piece can play while the next is made.
        for piece in pieces:
            chunk = self._speech(model, credentials, piece, voice, audio_format)
            yield chunk

    def _speech(self, model: str, credentials: dict, text: str, voice: str, audio_format: str) -> bytes:
        """One POST /audio/speech request: OpenAI's body, plus Lokutor's optional language."""
        body = {"model": model, "input": text, "voice": voice, "response_format": audio_format}
        language = language_of(credentials)
        if language:
            body["language"] = language
        resp = post(
            f"{base_url(credentials)}/audio/speech",
            headers={**auth_headers(credentials), "Content-Type": "application/json"},
            json=body,
        )
        raise_for_response(resp)
        if not resp.content:
            raise InvokeBadRequestError("Lokutor returned no audio")
        return resp.content

    def _pieces(self, model: str, credentials: dict, text: str) -> list[str]:
        """Split text over the 5,000-character request limit on sentence ends, as Dify's OpenAI plugin does."""
        limit = min(self._get_model_word_limit(model, credentials) or CHAR_LIMIT, CHAR_LIMIT)
        if len(text) <= limit:
            return [text.strip()]
        groups = self._split_text_into_sentences(org_text=text, max_length=limit)
        return split_text(list(groups), limit)

    def _format(self, model: str, credentials: dict) -> str:
        audio_type = (self._get_model_audio_type(model, credentials) or "mp3").lower()
        return audio_type if audio_type in FORMATS else "mp3"

    def _voice(self, model: str, credentials: dict, voice: str) -> str:
        voices = self.get_tts_model_voices(model=model, credentials=credentials) or []
        if voice in {v["value"] for v in voices}:
            return voice
        default = self._get_model_default_voice(model, credentials)
        return str(default or "F1")

    def validate_credentials(self, model: str, credentials: dict, user: str | None = None) -> None:
        # The cheapest call that proves the key: two characters of speech.
        try:
            self._speech(model, credentials, "Hi", "F1", self._format(model, credentials))
        except Exception as ex:
            raise CredentialsValidateFailedError(str(ex)) from ex

    @property
    def _invoke_error_mapping(self) -> dict[type[InvokeError], list[type[Exception]]]:
        return common_invoke_error_mapping()
