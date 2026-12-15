import json
import logging
import os
import re
import subprocess
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from sqlalchemy import select, update

from .db import AIReply, ReplySpeech, Session

logger = logging.getLogger(__name__)
media_type = "audio/mpeg"
audio_limit = 8 * 1024 * 1024


def configured():
    return all(os.getenv(name) for name in ("LIARA_TTS_BASE_URL", "LIARA_TTS_API_KEY", "TTS_MODEL_NAME"))


def speech_chunks(text):
    for sentence in re.split(r"(?<=[.!?…])\s+|\n+", text.strip()):
        words = sentence.split()
        for start in range(0, len(words), 18):
            yield " ".join(words[start:start + 18])


def request_audio(text, output_format):
    base = os.environ["LIARA_TTS_BASE_URL"]
    if urlsplit(base).scheme != "https":
        raise ValueError("TTS endpoint must use HTTPS")
    payload = {"model": os.environ["TTS_MODEL_NAME"], "input": text, "response_format": output_format}
    if voice := os.getenv("TTS_VOICE", "").strip():
        payload["voice"] = voice
    request = Request(base.rstrip("/") + "/audio/speech", json.dumps(payload).encode(), {
        "Authorization": f"Bearer {os.environ['LIARA_TTS_API_KEY']}",
        "Content-Type": "application/json",
    })
    with urlopen(request, timeout=45) as response:
        allowed = {media_type, "audio/mp3", "application/octet-stream"} if output_format == "mp3" else {"audio/pcm"}
        if response.headers.get_content_type() not in allowed:
            raise ValueError("Unexpected TTS format")
        if output_format == "pcm" and (response.headers.get_param("rate") != "24000" or response.headers.get_param("channels") != "1"):
            raise ValueError("Unexpected PCM parameters")
        audio = response.read(audio_limit + 1)
    if not audio or len(audio) > audio_limit:
        raise ValueError("Invalid TTS audio size")
    return audio


def synthesize(text):
    from imageio_ffmpeg import get_ffmpeg_exe

    ffmpeg = [get_ffmpeg_exe(), "-v", "error", "-protocol_whitelist", "pipe"]
    output_format = os.getenv("TTS_RESPONSE_FORMAT", "mp3")
    if output_format not in {"mp3", "pcm"}:
        raise ValueError("Unsupported TTS response format")
    pcm = bytearray()
    for chunk in speech_chunks(text):
        audio = request_audio(chunk, output_format)
        decoded = audio if output_format == "pcm" else subprocess.run(
            [*ffmpeg, "-f", "mp3", "-i", "pipe:0", "-ar", "24000", "-ac", "1", "-f", "s16le", "pipe:1"],
            input=audio, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=20,
        ).stdout
        if not decoded:
            raise ValueError("Empty decoded TTS audio")
        if pcm:
            pcm.extend(bytes(5760))
        pcm.extend(decoded)
    if not pcm:
        raise ValueError("Empty TTS text")
    return subprocess.run(
        [*ffmpeg, "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", "pipe:0",
         "-af", "atempo=0.85", "-f", "mp3", "pipe:1"],
        input=pcm, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=20,
    ).stdout


def recover():
    with Session.begin() as db:
        db.execute(update(ReplySpeech).where(ReplySpeech.status == "processing").values(status="pending"))


def process_next():
    ready = select(ReplySpeech.message_id).where(ReplySpeech.status == "pending").order_by(ReplySpeech.message_id).limit(1).scalar_subquery()
    with Session.begin() as db:
        message_id = db.scalar(update(ReplySpeech).where(ReplySpeech.message_id == ready, ReplySpeech.status == "pending")
                               .values(status="processing").returning(ReplySpeech.message_id))
        if message_id is None:
            return False
        text = db.scalar(select(AIReply.text).where(AIReply.message_id == message_id))
    try:
        audio, status = synthesize(text), "done"
    except Exception as error:
        logger.warning("Reply speech failed for message %s: %s", message_id, type(error).__name__)
        audio, status = None, "failed"
    with Session.begin() as db:
        db.execute(update(ReplySpeech).where(ReplySpeech.message_id == message_id).values(audio=audio, status=status))
    return True


def run(stop):
    while not stop.is_set():
        try:
            if process_next():
                continue
        except Exception as error:
            logger.warning("Reply speech queue unavailable: %s", type(error).__name__)
        stop.wait(1)
