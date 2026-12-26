import base64
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from anyio import to_thread
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import rag, voice
from .config import DEMO_USERS, settings
from .graph import Helpdesk

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("helpdesk.api")
MAX_AUDIO_BYTES = 5 * 1024 * 1024
ThreadId = Annotated[str, Field(min_length=8, max_length=64, pattern=r"^[\w-]+$")]


@asynccontextmanager
async def lifespan(app: FastAPI):
    count = await to_thread.run_sync(rag.ingest)
    log.info("indexed %s policy sections", count)
    app.state.helpdesk = Helpdesk()
    yield


app = FastAPI(title="HR/IT helpdesk agent", lifespan=lifespan)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    actor_id: str
    thread_id: ThreadId


async def _ask(message: str, actor_id: str, thread_id: str, channel: str) -> dict:
    if actor_id not in DEMO_USERS:
        raise HTTPException(403, "Unknown user")
    try:
        return await app.state.helpdesk.ask(message, actor_id, thread_id, channel)
    except Exception as error:
        log.exception("request failed")
        raise HTTPException(
            503, "The assistant is unavailable. Check the server log (LLM key, MCP server, database)."
        ) from error


@app.get("/healthz")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/config")
def config() -> dict:
    return {"company": settings.company_name, "model": settings.llm_model, "users": DEMO_USERS}


@app.post("/api/chat")
async def chat(body: ChatRequest) -> dict:
    return await _ask(body.message, body.actor_id, body.thread_id, "text")


@app.post("/api/voice")
async def speak(
    audio: Annotated[UploadFile, File()],
    actor_id: Annotated[str, Form()],
    thread_id: Annotated[ThreadId, Form()],
) -> dict:
    data = await audio.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Recording is too long")
    try:
        transcript = await to_thread.run_sync(voice.transcribe, data)
    except Exception as error:
        log.exception("transcription failed")
        raise HTTPException(422, "That recording could not be read") from error
    if not transcript:
        raise HTTPException(422, "I didn't hear a question. Please try again.")
    # The transcript takes the same path as typed text, so every guardrail applies to it.
    result = await _ask(transcript[:2000], actor_id, thread_id, "voice")
    wav = await to_thread.run_sync(voice.synthesise, result["answer"])
    return {**result, "transcript": transcript, "audio": base64.b64encode(wav).decode()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")
