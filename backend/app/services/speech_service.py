
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape


class SpeechServiceError(Exception):
    """Raised when Azure Speech synthesis fails."""


class AzureSpeechService:
    """Converts text into MP3 audio using Azure Speech REST API."""

    MAX_TEXT_LENGTH = 12000
    DEFAULT_VOICE = "en-US-JennyNeural"
    OUTPUT_FORMAT = "audio-16khz-128kbitrate-mono-mp3"

    def __init__(self):
        self.api_key = os.getenv("AZURE_SPEECH_KEY")
        self.region = os.getenv("AZURE_SPEECH_REGION", "").strip().lower()

    def synthesize_mp3(self, text: str) -> bytes:
        """Synthesize text and return MP3 audio bytes."""

        if not self.api_key or not self.region:
            raise SpeechServiceError(
                "Azure Speech is not configured. Check the backend environment."
            )

        if not re.fullmatch(r"[a-z0-9-]+", self.region):
            raise SpeechServiceError("Invalid Azure Speech region configuration.")

        if not isinstance(text, str) or not text.strip():
            raise SpeechServiceError("Text cannot be empty.")

        text = text.strip()

        if len(text) > self.MAX_TEXT_LENGTH:
            raise SpeechServiceError(
                f"Text exceeds the {self.MAX_TEXT_LENGTH}-character limit."
            )

        safe_text = escape(text)

        ssml = (
            '<speak version="1.0" xml:lang="en-US">'
            f'<voice name="{self.DEFAULT_VOICE}">{safe_text}</voice>'
            "</speak>"
        )

        endpoint = (
            f"https://{self.region}.tts.speech.microsoft.com"
            "/cognitiveservices/v1"
        )

        request = Request(
            endpoint,
            data=ssml.encode("utf-8"),
            headers={
                "Ocp-Apim-Subscription-Key": self.api_key,
                "Content-Type": "application/ssml+xml",
                "X-Microsoft-OutputFormat": self.OUTPUT_FORMAT,
                "User-Agent": "CloudForge/1.0",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=45) as response:
                audio_bytes = response.read()
                content_type = response.headers.get("Content-Type", "")

        except HTTPError as exc:
            if exc.code in (401, 403):
                message = (
                    "Azure Speech authentication failed. "
                    "Check the Speech key and region."
                )
            elif exc.code == 429:
                message = "Azure Speech rate limit or quota was reached."
            else:
                message = f"Azure Speech returned HTTP {exc.code}."

            raise SpeechServiceError(message) from exc

        except URLError as exc:
            raise SpeechServiceError(
                "Could not connect to Azure Speech. Check the network connection."
            ) from exc

        except TimeoutError as exc:
            raise SpeechServiceError(
                "Azure Speech request timed out."
            ) from exc

        if not audio_bytes:
            raise SpeechServiceError("Azure Speech returned empty audio.")

        if content_type and "audio" not in content_type.lower():
            raise SpeechServiceError(
                "Azure Speech returned an unexpected response format."
            )

        return audio_bytes
