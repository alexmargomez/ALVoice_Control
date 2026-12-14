import asyncio
from typing import AsyncIterator
import edge_tts
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from app.config import get_settings
from app.models import User
from app.security.dependencies import get_current_user

router = APIRouter(prefix="/api/voice", tags=["voice"])

ALLOWED_NEURAL_VOICES = {
    "es-CO-SalomeNeural",
    "es-CO-GonzaloNeural",
    "es-MX-DaliaNeural",
    "es-MX-JorgeNeural",
    "es-ES-ElviraNeural",
    "es-ES-AlvaroNeural",
}


class TtsSynthesisInput(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    voice: str = Field(default="", max_length=64)


def _resolve_voice_and_text(raw_text: str, requested_voice: str) -> tuple[str, str, str]:
    clean_text = " ".join(raw_text.split()).strip()
    if not clean_text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Texto vacío.")

    settings = get_settings()
    chosen_voice = requested_voice.strip() if requested_voice.strip() in ALLOWED_NEURAL_VOICES else settings.tts_voice
    if chosen_voice not in ALLOWED_NEURAL_VOICES:
        chosen_voice = "es-CO-SalomeNeural"
    return clean_text, chosen_voice, settings.tts_rate


async def open_neural_mp3_stream(text: str, voice: str, rate: str) -> AsyncIterator[bytes]:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    stream = communicate.stream()
    first_chunk = b""
    async for event in stream:
        if event.get("type") == "audio" and event.get("data"):
            first_chunk = event["data"]
            break
    if not first_chunk:
        raise RuntimeError("Empty audio stream")

    async def iterator() -> AsyncIterator[bytes]:
        yield first_chunk
        async for event in stream:
            if event.get("type") == "audio" and event.get("data"):
                yield event["data"]

    return iterator()


async def synthesize_neural_mp3(text: str, voice: str, rate: str) -> bytes:
    stream = await open_neural_mp3_stream(text, voice, rate)
    chunks: list[bytes] = []
    async for chunk in stream:
        chunks.append(chunk)
    return b"".join(chunks)


@router.get("/tts")
async def stream_spoken_audio(
    text: str = Query(min_length=1, max_length=600),
    voice: str = Query(default="", max_length=64),
    _: User = Depends(get_current_user),
):
    clean_text, chosen_voice, rate = _resolve_voice_and_text(text, voice)
    try:
        audio_iter = await asyncio.wait_for(
            open_neural_mp3_stream(clean_text, chosen_voice, rate),
            timeout=6.0,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Síntesis neuronal temporalmente no disponible.",
        ) from exc

    return StreamingResponse(
        audio_iter,
        media_type="audio/mpeg",
        headers={"Cache-Control": "no-store"},
    )


@router.post("/tts")
async def generate_spoken_audio(
    payload: TtsSynthesisInput,
    _: User = Depends(get_current_user),
):
    clean_text, chosen_voice, rate = _resolve_voice_and_text(payload.text, payload.voice)
    try:
        audio_bytes = await asyncio.wait_for(
            synthesize_neural_mp3(clean_text, chosen_voice, rate),
            timeout=8.0,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Síntesis neuronal temporalmente no disponible.",
        ) from exc

    if not audio_bytes:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No se recibieron datos de audio.",
        )

    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={"Cache-Control": "no-store"},
    )
