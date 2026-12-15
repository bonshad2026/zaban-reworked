import logging
import os
import subprocess
import threading
from time import perf_counter

from sqlalchemy import select, update

from .db import Message, Session, Transcription

logger = logging.getLogger(__name__)
workers = int(os.getenv("WHISPERX_WORKERS", "1"))
cpu_threads = int(os.getenv("WHISPERX_CPU_THREADS", "2"))
if min(workers, cpu_threads) < 1:
    raise ValueError("WhisperX worker and thread counts must be at least 1")
shared_model = None
local = threading.local()
model_lock = threading.Lock()
aligners = {}


def pipeline(language):
    import torch
    import whisperx
    from whisperx.asr import WhisperModel

    global shared_model
    if not hasattr(local, "pipeline"):
        with model_lock:
            architecture = os.getenv("WHISPERX_MODEL", "base")
            if shared_model is None:
                torch.set_num_threads(cpu_threads)
                shared_model = WhisperModel(
                    architecture, device="cpu", compute_type="int8", cpu_threads=cpu_threads, num_workers=workers,
                )
            local.pipeline = whisperx.load_model(
                architecture, "cpu", model=shared_model, language=language, vad_method="silero",
            )
    return local.pipeline


def aligner(language):
    import whisperx

    with model_lock:
        if language not in aligners:
            aligners[language] = whisperx.load_align_model(language_code=language, device="cpu")
        return aligners[language]


def decode_audio(data: bytes):
    from imageio_ffmpeg import get_ffmpeg_exe

    return subprocess.run(
        [get_ffmpeg_exe(), "-v", "error", "-protocol_whitelist", "pipe", "-i", "pipe:0", "-t", "65", "-vn", "-ac", "1",
         "-ar", "16000", "-f", "s16le", "pipe:1"],
        input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=30,
    ).stdout


def transcribe(data: bytes):
    import numpy as np
    import whisperx

    pcm = decode_audio(data)
    audio = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
    if not audio.size:
        raise ValueError("Empty audio")
    language = os.getenv("WHISPERX_LANGUAGE") or None
    result = pipeline(language).transcribe(audio, batch_size=4, language=language)
    segments = result["segments"]
    text = " ".join(segment["text"].strip() for segment in segments).strip()
    if not text:
        return "", []
    alignment_model, metadata = aligner(result["language"])
    aligned = whisperx.align(segments, alignment_model, metadata, audio, "cpu")
    words = [
        {"word": item["word"], "start": float(item["start"]), "end": float(item["end"])}
        for item in aligned["word_segments"] if "start" in item and "end" in item
    ]
    return text, words


def recover_interrupted():
    with Session.begin() as db:
        db.execute(update(Transcription).where(Transcription.status == "processing").values(status="pending"))


def process_next():
    next_id = (
        select(Transcription.message_id).where(Transcription.status == "pending")
        .order_by(Transcription.message_id).limit(1).scalar_subquery()
    )
    with Session.begin() as db:
        message_id = db.scalar(
            update(Transcription).where(Transcription.message_id == next_id, Transcription.status == "pending")
            .values(status="processing").returning(Transcription.message_id)
        )
    if message_id is None:
        return False
    started = perf_counter()
    with Session() as db:
        data = db.get(Message, message_id).audio
    try:
        text, words = transcribe(data)
        status = "done" if text else "empty"
    except Exception:
        logger.exception("Transcription failed for message %s", message_id)
        text, words, status = None, [], "failed"
    with Session.begin() as db:
        db.execute(
            update(Transcription).where(Transcription.message_id == message_id)
            .values(text=text, words=words, status=status)
        )
    logger.info("Transcription %s for message %s in %.2fs", status, message_id, perf_counter() - started)
    return True


def run(stop: threading.Event):
    try:
        language = os.getenv("WHISPERX_LANGUAGE") or None
        pipeline(language)
        if language:
            aligner(language)
        logger.info("Transcription worker ready")
    except Exception:
        logger.warning("Transcription warmup failed; will retry on demand", exc_info=True)
    while not stop.is_set():
        try:
            if process_next():
                continue
        except Exception:
            logger.exception("Transcription queue unavailable")
        stop.wait(1)
