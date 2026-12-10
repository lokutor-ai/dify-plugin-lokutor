# Privacy policy: Lokutor plugin for Dify

Text and audio are sent to Lokutor's API (`https://api.lokutor.com`, or the base URL you configure) to produce the output, which is returned to Dify. The plugin has no server of its own and collects nothing else.

## What is sent to Lokutor

- **Text to speech:** the text to be spoken, the chosen voice (F1-F5, M1-M5), the model name and audio format, and the language code if you set one.
- **Speech to text:** the audio file to transcribe, the model name, and the language code if you set one.
- **Every request:** your Lokutor API key, as a bearer token.
- When you save the credentials, one test synthesis of two characters ("Hi") checks the key.

## What the plugin stores

Nothing. The API key is kept in Dify's credential store. The plugin writes no files and keeps no logs of text, audio or transcripts; error messages from Lokutor are passed to Dify as they are.

## What Lokutor does with it

Processing, retention, billing and any sharing with third parties are governed by Lokutor's terms and privacy policy: https://lokutor.com/privacy-policy

## Contact

contact@lokutor.com
