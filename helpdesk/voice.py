"""Speech in and out, running locally: Whisper for speech-to-text, Piper for text-to-speech."""

import io
import re
import wave
from functools import lru_cache

from faster_whisper import WhisperModel
from piper_tts import PiperVoice

from .config import settings

_DIGITS = {
    "zero": "0", "oh": "0", "o": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
}
_D = r"(?:\d|" + "|".join(sorted(_DIGITS, key=len, reverse=True)) + ")"
_SPOKEN_ID = re.compile(rf"\be[\s,.-]*({_D})[\s,-]*({_D})[\s,-]*({_D})\b", re.IGNORECASE)


@lru_cache
def _stt() -> WhisperModel:
    return WhisperModel(
        settings.whisper_model, device="cpu", compute_type="int8",
        download_root=str(settings.model_dir / "whisper"),
    )


@lru_cache
def _tts() -> PiperVoice:
    return PiperVoice.load(settings.model_dir / "piper" / f"{settings.piper_voice}.onnx")


def fix_employee_ids(text: str) -> str:
    """People say 'E one oh two'; the records say E102."""
    return _SPOKEN_ID.sub(
        lambda m: "E" + "".join(_DIGITS.get(d.lower(), d) for d in m.groups()), text
    )


def transcribe(audio: bytes) -> str:
    segments, _ = _stt().transcribe(
        io.BytesIO(audio), language="en", vad_filter=True,
        initial_prompt="HR and IT helpdesk. Employee IDs such as E102. VPN, MFA, laptop, casual leave.",
    )
    return fix_employee_ids(" ".join(s.text.strip() for s in segments).strip())


def speakable(answer: str) -> str:
    text = re.sub(r"\s*\[\d+\]", "", answer)  # citation markers
    text = re.sub(r"\[(\w+) REDACTED\]", lambda m: m[1].replace("_", " ").lower() + " hidden", text)
    text = re.sub(r"[*_`#]+", "", text)
    return re.sub(r"\bE(\d)(\d)(\d)\b", r"E \1 \2 \3", text)


def synthesise(answer: str) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        _tts().synthesize_wav(speakable(answer), wav)
    return buffer.getvalue()
