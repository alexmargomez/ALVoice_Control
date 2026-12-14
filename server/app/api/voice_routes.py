import asyncio
import edge_tts
from fastapi import APIRouter, Depends, HTTPException, Response, status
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


async def synthesize_neural_mp3(text: str, voice: str, rate: str) -> bytes:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    chunks: list[bytes] = []
    async for event in communicate.stream():
        if event.get("type") == "audio" and event.get("data"):
            chunks.append(event["data"])
    return b"".join(chunks)


@router.post("/tts")
async def generate_spoken_audio(
    payload: TtsSynthesisInput,
    _: User = Depends(get_current_user),
):
    clean_text = " ".join(payload.text.split()).strip()
    if not clean_text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Texto vacío.")

    settings = get_settings()
    chosen_voice = payload.voice.strip() if payload.voice.strip() in ALLOWED_NEURAL_VOICES else settings.tts_voice
    if chosen_voice not in ALLOWED_NEURAL_VOICES:
        chosen_voice = "es-CO-SalomeNeural"

    try:
        audio_bytes = await asyncio.wait_for(
            synthesize_neural_mp3(clean_text, chosen_voice, settings.tts_rate),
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
