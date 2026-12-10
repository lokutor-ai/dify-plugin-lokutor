# Lokutor for Dify

Model provider plugin for [Dify](https://dify.ai): Lokutor's own speech models, through Lokutor's OpenAI-compatible audio API.

| Model type | Model | What it does |
| --- | --- | --- |
| Text to speech | `tts-1` | Ten voices, MP3 output. The default. |
| Text to speech | `versa-2.0` | The same model and voices, WAV output (kept from version 0.0.1). |
| Speech to text | `whisper-1` | MP3, M4A, WebM, WAV or OGG files up to 25 MB; text with punctuation and casing. The default. |
| Speech to text | `conv-2.0` | The same recogniser (kept from version 0.0.1). |

Languages: English, Spanish, Catalan, Galician, Basque, Portuguese, French, Italian, German, Dutch, Polish, Romanian and Russian. Every voice speaks all thirteen.

| Voice | Name | Voice | Name |
| --- | --- | --- | --- |
| F1 | Claire | M1 | James |
| F2 | Sophie | M2 | Oliver |
| F3 | Emma | M3 | Lucas |
| F4 | Maria | M4 | Ethan |
| F5 | Isabella | M5 | Noah |

## Setup

1. Create an account at https://app.lokutor.com and make an API key (**Dashboard > API keys**). New accounts get $5 of credit, no card needed.
2. In Dify, open **Settings > Model Provider**, install **Lokutor** from the Marketplace and paste the API key.
3. Optional fields:
   - **API Base URL**: default `https://api.lokutor.com/v1`. Change it only if Lokutor gave you another endpoint.
   - **Language**: a language code, or *Detect* to let Lokutor decide from the text or the audio. Set it when you know the language.
4. In **System Model Settings**, choose `tts-1` as the text-to-speech model and `whisper-1` as the speech-to-text model.

Saving the key makes one two-character test synthesis ("Hi") to check it.

## Usage

- **Text to speech:** turn on *Text to Speech* in an app's features and pick a voice (F1-F5, M1-M5). Dify reads the app's replies aloud with it.
- **Speech to text:** turn on *Speech to Text* in an app's features; what users say into the microphone is transcribed by `whisper-1`.
- Plugins and workflows that invoke a TTS or speech-to-text model can use these models too.

## Connection requirements

The plugin makes HTTPS requests to the API base URL (by default `https://api.lokutor.com/v1`), with the API key as a bearer token:

- `POST /audio/speech` (JSON: `model`, `input`, `voice`, `response_format`, and `language` when one is set)
- `POST /audio/transcriptions` (multipart: `model`, `file`, and `language` when one is set)

Your Dify instance must be able to reach that host. Nothing else is contacted.

## Pricing

Billed to your Lokutor account: text to speech $4.10 per million characters, speech to text $0.0014 per minute of audio (rate card 2026-12-10.1; the current card is at https://api.lokutor.com/v1/pricing).

## Things to know

- **`tts-1` always returns MP3.** Lokutor's API also serves Opus, WAV and raw PCM, but Dify checks the audio it receives against the type the model declares, so each model asks for exactly one format: MP3 for `tts-1`, WAV for `versa-2.0`.
- Speech is made at normal speed: Dify has no speed setting for text-to-speech models.
- Text over 5,000 characters is split at sentence ends and sent as several requests; MP3 pieces play in order, WAV pieces are joined into one file.
- Speech to text takes files up to 25 MB.
- Errors from Lokutor (an invalid key, an empty balance, a rate limit) are shown in Dify as they are.

## Changes in 0.0.2

- New default models `tts-1` (MP3) and `whisper-1`, on Lokutor's OpenAI-compatible endpoints.
- Speech to text accepts MP3, M4A, WebM and OGG as well as WAV (0.0.1 refused anything but WAV).
- Thirteen languages (0.0.1 had nine): Dutch, Polish, Romanian and Russian added.
- `versa-2.0` and `conv-2.0` keep working as before, so apps set up with 0.0.1 need no change. `versa-2.0` now calls `POST /audio/speech` (WAV) instead of `POST /tts/synthesize`: if you point the plugin at a custom base URL, that endpoint must exist there.
- Checking the key costs two characters of speech instead of five.

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/python -m pytest                                              # unit tests, HTTP mocked
.venv/bin/python -m pytest tests/test_live.py -s                       # live round trip, key from the environment
dify plugin package .                                                   # builds the .difypkg
```

Source: https://github.com/lokutor-ai/dify-plugin-lokutor. Contact: contact@lokutor.com. Privacy: [PRIVACY.md](PRIVACY.md). License: MIT.
