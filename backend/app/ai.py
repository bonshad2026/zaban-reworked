import json
import logging
import os
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from sqlalchemy import select, update

from .db import AIReply, Message, ReplySpeech, Session, Transcription
from .tts import configured as speech_configured

logger = logging.getLogger(__name__)
prompt = (
    "You are a friendly English conversation partner. Reply in natural, conversational English "
    "using one or two short sentences. Respond directly to what the learner just said. "
    "Ask at most one brief follow-up question when it helps the conversation flow. "
    "Avoid lists and lengthy explanations."
)


def complete(messages):
    provider = os.getenv("AI_PROVIDER", "openai")
    key = os.getenv("AI_API_KEY")
    model = os.getenv("AI_MODEL")
    if not key or not model:
        raise RuntimeError("AI credentials are not configured")
    if provider == "anthropic":
        base = os.getenv("AI_BASE_URL") or "https://api.anthropic.com/v1"
        path = "/messages"
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
        payload = {"model": model, "messages": messages, "system": prompt, "max_tokens": 300}
    elif provider == "openai":
        base = os.getenv("AI_BASE_URL") or "https://api.openai.com/v1"
        path = "/chat/completions"
        headers = {"Authorization": f"Bearer {key}"}
        payload = {"model": model, "messages": [{"role": "system", "content": prompt}, *messages], "max_tokens": 300}
    else:
        raise ValueError("Unknown AI provider")
    if urlsplit(base).scheme != "https":
        raise ValueError("AI endpoint must use HTTPS")
    request = Request(base.rstrip("/") + path, json.dumps(payload).encode(), {"Content-Type": "application/json", **headers})
    with urlopen(request, timeout=35) as response:
        result = json.load(response)
    text = ("".join(block["text"] for block in result["content"] if block.get("type") == "text")
            if provider == "anthropic" else result["choices"][0]["message"]["content"])
    if not text or not text.strip():
        raise ValueError("Empty AI reply")
    return text.strip()


def recover():
    with Session.begin() as db:
        db.execute(update(AIReply).where(AIReply.status == "processing").values(status="pending"))


def process_next():
    ready = (
        select(AIReply.message_id).join(Message, Message.id == AIReply.message_id)
        .outerjoin(Transcription, Transcription.message_id == Message.id)
        .where(AIReply.status == "pending", (Message.text.is_not(None)) | Transcription.status.in_(["done", "empty", "failed"]))
        .order_by(AIReply.message_id).limit(1).scalar_subquery()
    )
    with Session.begin() as db:
        message_id = db.scalar(update(AIReply).where(AIReply.message_id == ready, AIReply.status == "pending")
                               .values(status="processing").returning(AIReply.message_id))
    if message_id is None:
        return False
    with Session() as db:
        target = db.get(Message, message_id)
        history = db.scalars(select(Message).where(Message.user_id == target.user_id, Message.id <= message_id)
                             .order_by(Message.id.desc()).limit(12)).all()
        turns = []
        for message in reversed(history):
            content = message.text or (message.transcription.text if message.transcription else None)
            if not content:
                continue
            turns.append({"role": "user", "content": content[:8000]})
            if message.reply and message.reply.status == "done":
                turns.append({"role": "assistant", "content": message.reply.text})
        target_text = target.text or (target.transcription.text if target.transcription else None)
    try:
        text = complete(turns) if target_text else None
        status = "done" if text else "skipped"
    except Exception as error:
        logger.warning("AI reply failed for message %s: %s", message_id, type(error).__name__)
        text, status = None, "failed"
    with Session.begin() as db:
        db.execute(update(AIReply).where(AIReply.message_id == message_id).values(text=text, status=status))
        if text and speech_configured():
            db.add(ReplySpeech(message_id=message_id, status="pending"))
    return True


def run(stop):
    while not stop.is_set():
        try:
            if process_next():
                continue
        except Exception as error:
            logger.warning("AI queue unavailable: %s", type(error).__name__)
        stop.wait(1)
