import base64
from dataclasses import dataclass

import httpx


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    raw: dict


@dataclass(frozen=True)
class SpeechResult:
    audio: bytes
    content_type: str


class VibeVoiceClient:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout_seconds: float,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds

    async def transcribe_bytes(
        self,
        *,
        audio: bytes,
        content_type: str,
        prompt: str | None = None,
    ) -> TranscriptionResult:
        data_url = self._to_data_url(audio, content_type)
        user_prompt = prompt or "Please transcribe the audio accurately."
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_prompt},
                        {"type": "audio_url", "audio_url": {"url": data_url}},
                    ],
                }
            ],
            "temperature": 0,
        }

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=self._headers(),
            )
            response.raise_for_status()
            raw = response.json()

        return TranscriptionResult(text=self._extract_text(raw), raw=raw)

    async def synthesize_speech(
        self,
        *,
        text: str,
        voice: str,
        pitch: str,
        response_format: str = "wav",
    ) -> SpeechResult:
        payload = {
            "model": self.model,
            "input": self._with_pitch_instruction(text, pitch),
            "voice": voice,
            "response_format": response_format,
            "pitch": pitch,
        }

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(
                f"{self.base_url}/audio/speech",
                json=payload,
                headers=self._headers(),
            )
            response.raise_for_status()

        return SpeechResult(
            audio=response.content,
            content_type=response.headers.get("content-type", self._content_type_for_format(response_format)),
        )

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    @staticmethod
    def _with_pitch_instruction(text: str, pitch: str) -> str:
        normalized = pitch.strip()
        if not normalized or normalized == "normal":
            return text
        return f"[Voice pitch: {normalized}.]\n{text}"

    @staticmethod
    def _content_type_for_format(response_format: str) -> str:
        return {
            "mp3": "audio/mpeg",
            "opus": "audio/opus",
            "aac": "audio/aac",
            "flac": "audio/flac",
            "wav": "audio/wav",
            "pcm": "audio/wav",
        }.get(response_format, "application/octet-stream")

    @staticmethod
    def _to_data_url(audio: bytes, content_type: str) -> str:
        encoded = base64.b64encode(audio).decode("ascii")
        return f"data:{content_type};base64,{encoded}"

    @staticmethod
    def _extract_text(raw: dict) -> str:
        choices = raw.get("choices") or []
        if not choices:
            return ""

        message = choices[0].get("message") or {}
        content = message.get("content", "")
        if isinstance(content, str):
            return content.strip()

        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, dict):
                    text = item.get("text")
                    if text:
                        parts.append(str(text))
                elif item:
                    parts.append(str(item))
            return "\n".join(parts).strip()

        return str(content).strip()
