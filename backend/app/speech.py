import logging
import os
import re
import subprocess
import threading
import wave
from io import BytesIO
from time import perf_counter, time

from imageio_ffmpeg import get_ffmpeg_exe
from sqlalchemy import select, update

from . import liara_stt
from .db import Message, Session, Transcription

logger = logging.getLogger(__name__)
transcription_timeout = int(os.getenv("LIARA_STT_TIMEOUT_SECONDS", "60"))
decode_timeout = 30
if transcription_timeout < 1:
    raise ValueError("Liara transcription timeout must be positive")


def decode_audio(data: bytes):
    return subprocess.run(
        [get_ffmpeg_exe(), "-v", "error", "-protocol_whitelist", "pipe", "-i", "pipe:0",
         "-t", "65", "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "pipe:1"],
        input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=decode_timeout,
    ).stdout


def decode_wav(data: bytes):
    pcm = decode_audio(data)
    if not pcm:
        return b""
    wav = BytesIO()
    with wave.open(wav, "wb") as output:
        output.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        output.writeframes(pcm)
    return wav.getvalue()


def transcribe(data: bytes):
    wav = decode_wav(data)
    return liara_stt.transcribe(wav, transcription_timeout) if wav else ("", [], [])


def pacing(data: bytes, word_count: int):
    if word_count < 10:
        return None
    pcm = decode_audio(data)
    duration = len(pcm) / 32000
    if duration < 3:
        return None
    analysis = subprocess.run(
        [get_ffmpeg_exe(), "-nostats", "-f", "s16le", "-ar", "16000", "-ac", "1", "-i", "pipe:0",
         "-af", "silencedetect=noise=-38dB:d=0.45", "-f", "null", "-"],
        input=pcm, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=decode_timeout,
    ).stderr.decode(errors="replace")
    starts = [float(value) for value in re.findall(r"silence_start: ([\d.]+)", analysis)]
    ends = [float(value) for value in re.findall(r"silence_end: ([\d.]+)", analysis)]
    pauses = list(zip(starts, ends))
    if pauses and pauses[0][0] <= 0.02:
        duration -= pauses.pop(0)[1]
    if pauses and pauses[-1][1] >= len(pcm) / 32000 - 0.02:
        start, end = pauses.pop()
        duration -= end - start
    if duration < 3:
        return None
    return {
        "duration_seconds": round(duration, 2),
        "approx_words_per_minute": round(word_count * 60 / duration),
        "quiet_intervals_seconds": [round(end - start, 2) for start, end in pauses],
    }


def recover_interrupted():
    with Session.begin() as db:
        db.execute(update(Transcription).where(
            Transcription.status == "processing",
            Transcription.claim_until.is_(None) | (Transcription.claim_until <= time()),
        ).values(status="failed", claim_until=None))


def process_next(worker):
    with Session.begin() as db:
        now = time()
        claim_until = now + transcription_timeout + decode_timeout + 30
        db.execute(update(Transcription).where(Transcription.status == "processing",
                     Transcription.claim_until <= now).values(status="failed", claim_until=None))
        candidate = (select(Transcription.message_id).where(Transcription.status == "pending")
                     .order_by(Transcription.message_id).limit(1))
        if db.get_bind().dialect.name == "postgresql":
            candidate = candidate.with_for_update(skip_locked=True)
        message_id = db.scalar(
            update(Transcription).where(Transcription.message_id == candidate.scalar_subquery(),
                                        Transcription.status == "pending")
            .values(status="processing", claim_until=claim_until).returning(Transcription.message_id)
        )
    if message_id is None:
        return False
    started = perf_counter()
    try:
        with Session() as db:
            data = db.get(Message, message_id).audio
        logger.info("Transcription started for message %s", message_id)
        text, words, segments = worker(data)
        status = "done" if text else "empty"
    except Exception:
        logger.exception("Transcription failed for message %s", message_id)
        text, words, segments, status = None, [], [], "failed"
    with Session.begin() as db:
        db.execute(
            update(Transcription).where(Transcription.message_id == message_id, Transcription.claim_until == claim_until)
            .values(text=text, words=words, segments=segments, status=status, claim_until=None)
        )
    logger.info("Transcription %s for message %s in %.2fs", status, message_id, perf_counter() - started)
    return True


def run(stop: threading.Event):
    while not stop.is_set():
        try:
            if process_next(transcribe):
                continue
        except Exception:
            logger.exception("Transcription queue unavailable")
        stop.wait(1)
