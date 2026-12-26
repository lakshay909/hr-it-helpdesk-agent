"""Fetch the local embedding and speech models once (about 270 MB)."""

from faster_whisper import WhisperModel
from piper_tts.download_voices import download_voice

from .config import settings
from .rag import embedder

if __name__ == "__main__":
    embedder()
    WhisperModel(
        settings.whisper_model, device="cpu", compute_type="int8",
        download_root=str(settings.model_dir / "whisper"),
    )
    target = settings.model_dir / "piper"
    target.mkdir(parents=True, exist_ok=True)
    download_voice(settings.piper_voice, target)
    print("models ready in", settings.model_dir)
