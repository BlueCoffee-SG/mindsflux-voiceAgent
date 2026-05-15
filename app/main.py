import asyncio
import json
from pathlib import Path

import httpx
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.vibevoice_client import VibeVoiceClient


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="VibeVoice ASR Client")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def get_client() -> VibeVoiceClient:
    settings = get_settings()
    return VibeVoiceClient(
        base_url=settings.vibevoice_base_url,
        api_key=settings.vibevoice_api_key,
        model=settings.vibevoice_model,
        timeout_seconds=settings.request_timeout_seconds,
    )


@app.get("/", response_class=HTMLResponse)
async def offline_page() -> str:
    return (STATIC_DIR / "offline.html").read_text(encoding="utf-8")


@app.get("/realtime", response_class=HTMLResponse)
async def realtime_page() -> str:
    return (STATIC_DIR / "realtime.html").read_text(encoding="utf-8")


@app.get("/tts", response_class=HTMLResponse)
async def tts_page() -> str:
    return (STATIC_DIR / "tts.html").read_text(encoding="utf-8")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/asr/offline")
async def offline_transcribe(
    file: UploadFile = File(...),
    prompt: str | None = Form(default=None),
) -> dict[str, object]:
    audio = await file.read()
    if not audio:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    content_type = file.content_type or "application/octet-stream"
    try:
        result = await get_client().transcribe_bytes(
            audio=audio,
            content_type=content_type,
            prompt=prompt,
        )
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:2000]
        raise HTTPException(status_code=502, detail=f"VibeVoice request failed: {detail}") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"VibeVoice is unavailable: {exc}") from exc

    settings = get_settings()
    return {
        "text": result.text,
        "model": settings.vibevoice_model,
        "filename": file.filename,
    }


@app.post("/api/tts/speech")
async def synthesize_speech(payload: dict[str, object]) -> Response:
    dialogue = build_dialogue(payload)
    if not dialogue:
        raise HTTPException(status_code=400, detail="TTS text is empty.")

    voice = str(payload.get("voice") or "default")
    pitch = str(payload.get("pitch") or "normal")
    response_format = str(payload.get("response_format") or "wav")

    try:
        result = await get_client().synthesize_speech(
            text=dialogue,
            voice=voice,
            pitch=pitch,
            response_format=response_format,
        )
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:2000]
        raise HTTPException(status_code=502, detail=f"VibeVoice TTS request failed: {detail}") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"VibeVoice TTS is unavailable: {exc}") from exc

    extension = "mp3" if result.content_type.startswith("audio/mpeg") else response_format
    return Response(
        content=result.audio,
        media_type=result.content_type,
        headers={"Content-Disposition": f'attachment; filename="vibevoice-tts.{extension}"'},
    )


def build_dialogue(payload: dict[str, object]) -> str:
    lines = payload.get("lines")
    if isinstance(lines, list):
        rendered: list[str] = []
        for item in lines[:80]:
            if not isinstance(item, dict):
                continue
            speaker = str(item.get("speaker") or "Speaker0").strip()
            text = str(item.get("text") or "").strip()
            speaker = normalize_speaker(speaker)
            if text:
                rendered.append(f"{speaker}: {text}")
        return "\n".join(rendered).strip()

    text = str(payload.get("text") or "").strip()
    return text


def normalize_speaker(speaker: str) -> str:
    lowered = speaker.lower().replace(" ", "")
    if lowered.startswith("speaker") and lowered[7:].isdigit():
        index = min(max(int(lowered[7:]), 0), 3)
        return f"Speaker{index}"
    if speaker.isdigit():
        index = min(max(int(speaker), 0), 3)
        return f"Speaker{index}"
    return speaker[:32] or "Speaker0"


@app.websocket("/ws/realtime")
async def realtime_transcribe(websocket: WebSocket) -> None:
    await websocket.accept()
    settings = get_settings()
    client = get_client()
    content_type = websocket.query_params.get("content_type", "audio/webm")
    prompt = websocket.query_params.get("prompt") or "Please transcribe this speech chunk accurately."

    buffer = bytearray()
    last_flush = asyncio.get_running_loop().time()
    sequence = 0

    async def flush(final: bool = False) -> None:
        nonlocal buffer, last_flush, sequence
        if not buffer:
            return

        audio = bytes(buffer)
        buffer = bytearray()
        sequence += 1
        await websocket.send_json({"type": "status", "message": "transcribing", "sequence": sequence})
        try:
            result = await client.transcribe_bytes(audio=audio, content_type=content_type, prompt=prompt)
        except Exception as exc:  # noqa: BLE001 - websocket should report provider errors.
            await websocket.send_json({"type": "error", "message": str(exc), "sequence": sequence})
            return

        last_flush = asyncio.get_running_loop().time()
        await websocket.send_json(
            {
                "type": "final" if final else "partial",
                "text": result.text,
                "sequence": sequence,
            }
        )

    try:
        await websocket.send_json(
            {
                "type": "ready",
                "flushSeconds": settings.realtime_flush_seconds,
                "minBytes": settings.realtime_min_bytes,
            }
        )
        while True:
            message = await websocket.receive()
            if "bytes" in message and message["bytes"]:
                buffer.extend(message["bytes"])
                now = asyncio.get_running_loop().time()
                should_flush = (
                    len(buffer) >= settings.realtime_min_bytes
                    and now - last_flush >= settings.realtime_flush_seconds
                )
                if should_flush:
                    await flush()
            elif "text" in message and message["text"]:
                try:
                    event = json.loads(message["text"])
                except json.JSONDecodeError:
                    event = {"type": message["text"]}
                if event.get("type") == "stop":
                    await flush(final=True)
                    await websocket.send_json({"type": "closed"})
                    await websocket.close()
                    return
                if event.get("type") == "flush":
                    await flush()
    except WebSocketDisconnect:
        return
