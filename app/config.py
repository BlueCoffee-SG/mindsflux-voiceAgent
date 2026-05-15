from functools import lru_cache
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    vibevoice_base_url: str
    vibevoice_api_key: str
    vibevoice_model: str
    request_timeout_seconds: float
    realtime_flush_seconds: float
    realtime_min_bytes: int


@lru_cache
def get_settings() -> Settings:
    return Settings(
        vibevoice_base_url=os.getenv("VIBEVOICE_BASE_URL", "http://localhost:8000/v1"),
        vibevoice_api_key=os.getenv("VIBEVOICE_API_KEY", "EMPTY"),
        vibevoice_model=os.getenv("VIBEVOICE_MODEL", "microsoft/VibeVoice-ASR-1.5B"),
        request_timeout_seconds=float(os.getenv("REQUEST_TIMEOUT_SECONDS", "120")),
        realtime_flush_seconds=float(os.getenv("REALTIME_FLUSH_SECONDS", "4")),
        realtime_min_bytes=int(os.getenv("REALTIME_MIN_BYTES", "32000")),
    )
