import asyncio
import hashlib
import json
import os
import secrets
import subprocess
import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from pwdlib import PasswordHash
from sqlalchemy import select, update
from sqlalchemy.orm import Session as OrmSession, object_session


from .db import AIReply, CommunicationProgress, CommunicationSubtopic, CommunicationTopic, ConversationSession, ConversationVoiceClock, LoginSession, Message, OxfordItem, ReplySpeech, Session, SessionMessage, Transcription, User
from .speech import decode_audio
from .evaluation import closing_reply_pending
from .levels import Level
from .tts import media_type as reply_audio_type
from .vocabulary import mark_word_seen, select_new_words

router = APIRouter(prefix="/api")
passwords = PasswordHash.recommended()
dummy_hash = passwords.hash(secrets.token_hex(32))
cookie_name = "zaban_rework_session"
session_seconds = 8 * 60 * 60
audio_limit = 8 * 1024 * 1024
audio_types = {"audio/webm", "audio/mp4", "audio/ogg", "audio/wav", "audio/mpeg", "audio/aac"}


def seed_demo():
    if os.getenv("ZABAN_DEMO_USERS") != "1":
        return
    with Session.begin() as db:
        for username in ("hamze", "ghanbari"):
            if db.scalar(select(User.id).where(User.username == username)) is None:
                db.add(User(username=username, password_hash=passwords.hash("123456")))


def database():
    with Session() as db:
        yield db


DB = Annotated[OrmSession, Depends(database)]


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(request: Request, db: DB) -> User:
    token = request.cookies.get(cookie_name)
    login = db.get(LoginSession, token_hash(token)) if token else None
    user = db.get(User, login.user_id) if login and login.expires > time.time() else None
    if user is None:
        raise HTTPException(401)
    return user


CurrentUser = Annotated[User, Depends(current_user)]


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)


class TextMessage(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


class ProfileUpdate(BaseModel):
    language_level: Level


class ConversationStart(BaseModel):
    minutes: int = Field(ge=1, le=10, strict=True)
    topic: str = Field(min_length=1, max_length=120)
    replace_id: int | None = None


def show_profile(user: User):
    return {"username": user.username, "language_level": user.language_level, "language_levels": list(Level)}


@router.post("/login")
def login(body: Login, request: Request, response: Response, db: DB):
    user = db.scalar(select(User).where(User.username == body.username.strip()))
    if not passwords.verify(body.password, user.password_hash if user else dummy_hash) or user is None:
        raise HTTPException(401)
    previous = request.cookies.get(cookie_name)
    if previous and (existing := db.get(LoginSession, token_hash(previous))):
        db.delete(existing)
    token = secrets.token_urlsafe(32)
    db.add(LoginSession(token_hash=token_hash(token), user_id=user.id, expires=int(time.time()) + session_seconds))
    db.commit()
    response.set_cookie(
        cookie_name, token, max_age=session_seconds, httponly=True, samesite="strict",
        secure=os.getenv("ZABAN_SECURE_COOKIE") == "1" or request.url.scheme == "https",
        path="/api",
    )
    return show_profile(user)


@router.get("/me")
def me(user: CurrentUser):
    return show_profile(user)


@router.get("/communication-topics")
def communication_topics(user: CurrentUser, db: DB):
    topics = db.scalars(select(CommunicationTopic).order_by(CommunicationTopic.id)).all()
    subtopics = db.scalars(select(CommunicationSubtopic).order_by(CommunicationSubtopic.id)).all()
    completed = set(db.scalars(select(CommunicationProgress.subtopic_id).where(CommunicationProgress.user_id == user.id)))
    grouped = {topic.id: [] for topic in topics}
    for subtopic in subtopics:
        if subtopic.topic_id in grouped:
            grouped[subtopic.topic_id].append({"id": subtopic.id, "title": subtopic.title, "title_fa": subtopic.title_fa, "completed": subtopic.id in completed})
    return [{"id": topic.id, "title": topic.title, "title_fa": topic.title_fa, "subtopics": grouped[topic.id]} for topic in topics]


@router.get("/vocabulary/new")
def new_vocabulary(user: CurrentUser, db: DB, count: int = Query(default=10, ge=1, le=100)):
    if not user.language_level:
        raise HTTPException(400, "Set a language level first")
    words = select_new_words(db, user, count)
    return [{"id": word.id, "value": word.value, "grammatical_role": word.grammatical_role,
             "level": word.level, "topic": word.topic,
             "pronunciation_uk": word.pronunciation_uk, "pronunciation_us": word.pronunciation_us,
             "senses": word.senses}
            for word in words]


@router.post("/vocabulary/{word_id}/seen", status_code=204)
def vocabulary_seen(word_id: int, user: CurrentUser, db: DB):
    if not user.language_level:
        raise HTTPException(400, "Set a language level first")
    word = db.get(OxfordItem, word_id)
    if word is None or word.item_type != "word" or word.level != user.language_level or word.topic is None:
        raise HTTPException(404, "Word not found for the current level")
    mark_word_seen(db, user, word)


@router.patch("/me")
def update_profile(body: ProfileUpdate, user: CurrentUser, db: DB):
    user.language_level = body.language_level.value
    db.commit()
    return show_profile(user)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: DB):
    token = request.cookies.get(cookie_name)
    if token and (login := db.get(LoginSession, token_hash(token))):
        db.delete(login)
        db.commit()
    response.delete_cookie(cookie_name, path="/api")


def show(message: Message):
    transcription = message.transcription
    reply = message.reply
    speech = reply.speech if reply else None
    audio_pending = speech is not None and speech.status in {"pending", "processing"}
    return {
        "id": message.id, "text": message.text, "kind": message.kind,
        "audio_url": f"/api/messages/{message.id}/audio" if message.mime else None,
        "reply": {
            "status": "pending" if audio_pending or reply.status == "processing" else reply.status,
            "text": None if audio_pending else reply.text,
            "audio_status": ("pending" if speech.status == "processing" else speech.status) if speech else None,
            "audio_url": f"/api/messages/{message.id}/reply-audio" if speech and speech.status == "done" else None,
        } if reply else None,
        "transcription": {
            "status": "pending" if transcription.status == "processing" else transcription.status,
            "text": transcription.text,
        } if transcription else None,
    }


def owned_session(session_id, user, db):
    session = db.scalar(select(ConversationSession).where(ConversationSession.id == session_id, ConversationSession.user_id == user.id))
    if session is None:
        raise HTTPException(404)
    return session


def show_session(session):
    now = time.time()
    clock = session.voice_clock
    remaining = max(0, clock.limit_ms - clock.used_ms) if clock else max(0, round((session.ends_at - now) * 1000))
    waiting = not remaining and session.status == "pending" and object_session(session).scalar(select(closing_reply_pending(session.id)))
    return {"id": session.id, "started_at": session.started_at, "ends_at": session.ends_at,
            "server_now": now, "voice_remaining_ms": remaining if clock else None, "language_level": session.language_level,
            "topic": session.topic,
            "status": "active" if remaining else "waiting_reply" if waiting else session.status, "report": session.report}


@router.get("/conversations/current")
def current_conversation(user: CurrentUser, db: DB):
    session = db.scalar(select(ConversationSession).where(ConversationSession.user_id == user.id)
                        .order_by(ConversationSession.id.desc()).limit(1))
    return show_session(session) if session else None


@router.post("/conversations", status_code=201)
def start_conversation(body: ConversationStart, user: CurrentUser, db: DB):
    topic = " ".join(body.topic.split())
    if not 1 <= len(topic.split()) <= 3:
        raise HTTPException(422, detail="Choose a topic of up to three words")
    db.execute(update(User).where(User.id == user.id).values(id=User.id))
    now = time.time()
    session = db.scalar(select(ConversationSession).where(ConversationSession.user_id == user.id, ConversationSession.open_at(now)))
    db.refresh(user)
    if user.language_level is None:
        raise HTTPException(409, detail="Choose a language level in your profile")
    if session:
        if session.id != body.replace_id:
            raise HTTPException(412, detail="Confirm replacing the active conversation")
        db.execute(update(ConversationSession).where(ConversationSession.id == session.id)
                   .values(status="cancelled", ends_at=now))
        db.refresh(session)
        if session.voice_clock:
            session.voice_clock.used_ms = session.voice_clock.limit_ms
    session = ConversationSession(user_id=user.id, started_at=now, ends_at=now, topic=topic,
                                  language_level=user.language_level,
                                  voice_clock=ConversationVoiceClock(limit_ms=body.minutes * 60_000))
    opener = Message(user_id=user.id, kind="opener", reply=AIReply(status="pending"))
    db.add_all([session, opener])
    db.flush()
    db.add(SessionMessage(message_id=opener.id, session_id=session.id))
    db.commit()
    return show_session(session)


@router.get("/conversations")
def evaluations(user: CurrentUser, db: DB):
    query = select(ConversationSession).where(ConversationSession.user_id == user.id, ~ConversationSession.open_at(time.time()))
    return [show_session(session) for session in db.scalars(query.order_by(ConversationSession.id.desc()))]


@router.get("/conversations/{session_id}")
def conversation(session_id: int, user: CurrentUser, db: DB):
    return show_session(owned_session(session_id, user, db))


@router.post("/conversations/{session_id}/retry-evaluation")
def retry_evaluation(session_id: int, user: CurrentUser, db: DB):
    session = owned_session(session_id, user, db)
    changed = db.scalar(update(ConversationSession)
                        .where(ConversationSession.id == session_id, ConversationSession.status.in_(("done", "failed")),
                               ~ConversationSession.open_at(time.time()))
                        .values(status="pending").returning(ConversationSession.id))
    if changed is None:
        raise HTTPException(409)
    db.commit()
    return show_session(session)


def message_query(session_id, user_id):
    return (select(Message).join(SessionMessage, SessionMessage.message_id == Message.id)
            .where(SessionMessage.session_id == session_id, Message.user_id == user_id).order_by(Message.id))


@router.get("/messages")
def messages(session_id: int, user: CurrentUser, db: DB):
    owned_session(session_id, user, db)
    return [show(message) for message in db.scalars(message_query(session_id, user.id))]


@router.get("/messages/events")
def message_events(request: Request, session_id: int, user: CurrentUser, db: DB,
                   ids: Annotated[list[int], Query(min_length=1, max_length=100)]):
    owned_session(session_id, user, db)
    query = message_query(session_id, user.id).where(Message.id.in_(ids))
    db.close()

    def snapshot():
        with Session() as connection:
            return [show(message) for message in connection.scalars(query)]

    async def events():
        previous = {}
        heartbeat = time.monotonic()
        while not await request.is_disconnected():
            items = await run_in_threadpool(snapshot)
            updates = [item for item in items if previous.get(item["id"]) != item]
            if updates:
                previous.update((item["id"], item) for item in updates)
                yield f"data: {json.dumps(updates, ensure_ascii=False)}\n\n"
                heartbeat = time.monotonic()
            if not any((item[key] or {}).get("status") == "pending"
                       for item in items for key in ("reply", "transcription")):
                yield "event: complete\ndata: {}\n\n"
                return
            if time.monotonic() - heartbeat >= 15:
                yield ": heartbeat\n\n"
                heartbeat = time.monotonic()
            await asyncio.sleep(1)

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"})


def save_message(db, session, message, duration_ms=0):
    db.execute(update(ConversationSession).where(ConversationSession.id == session.id)
               .values(ends_at=ConversationSession.ends_at))
    db.expire(session)
    if show_session(session)["status"] != "active":
        raise HTTPException(409)
    if duration_ms and session.voice_clock:
        session.voice_clock.used_ms += duration_ms
        if session.voice_clock.used_ms >= session.voice_clock.limit_ms:
            session.ends_at = time.time()
    db.add(message)
    db.flush()
    db.add(SessionMessage(message_id=message.id, session_id=session.id))
    db.commit()
    return {**show(message), "session": show_session(session)}


@router.post("/messages", status_code=201)
def send_text(body: TextMessage, session_id: int, user: CurrentUser, db: DB):
    if not (content := body.text.strip()):
        raise HTTPException(422)
    message = Message(user_id=user.id, text=content, reply=AIReply(status="pending"))
    return save_message(db, owned_session(session_id, user, db), message)


@router.post("/messages/audio", status_code=201)
async def send_audio(request: Request, session_id: int, user: CurrentUser, db: DB):
    session = owned_session(session_id, user, db)
    if show_session(session)["status"] != "active":
        raise HTTPException(409)
    mime = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if mime == "video/mp4":
        mime = "audio/mp4"
    if mime not in audio_types:
        raise HTTPException(415)
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > audio_limit:
            raise HTTPException(413)
        data.extend(chunk)
    if not data:
        raise HTTPException(422)
    audio_bytes = bytes(data)
    duration_ms = 0
    if session.voice_clock:
        try:
            pcm = await run_in_threadpool(decode_audio, audio_bytes)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            raise HTTPException(422) from None
        if not pcm:
            raise HTTPException(422)
        duration_ms = (len(pcm) + 31) // 32
    message = Message(user_id=user.id, mime=mime, audio=audio_bytes, transcription=Transcription(status="pending"), reply=AIReply(status="pending"))
    return save_message(db, session, message, duration_ms)


@router.post("/messages/{message_id}/retry-reply")
def retry_reply(message_id: int, user: CurrentUser, db: DB):
    message = db.scalar(select(Message).where(Message.id == message_id, Message.user_id == user.id))
    if not message:
        raise HTTPException(404)
    changed = db.scalar(update(AIReply).where(AIReply.message_id == message_id, AIReply.status == "failed")
                        .values(status="pending", text=None).returning(AIReply.message_id))
    if changed is None:
        raise HTTPException(409)
    db.commit()
    return show(message)


@router.get("/messages/{message_id}/details/{side}")
def message_details(message_id: int, side: str, user: CurrentUser, db: DB, response: Response):
    message = db.scalar(select(Message).where(Message.id == message_id, Message.user_id == user.id))
    if not message:
        raise HTTPException(404)
    response.headers["Cache-Control"] = "private, no-store"
    if side == "learner":
        transcript = message.transcription
        return {"words": transcript.words or [], "segments": transcript.segments or []} if transcript else {}
    if side == "teacher" and message.reply and message.reply.status == "done":
        return {"raw": message.reply.raw_response, "reply": message.reply.text}
    raise HTTPException(404)


@router.get("/messages/{message_id}/audio")
def audio(message_id: int, user: CurrentUser, db: DB):
    message = db.scalar(select(Message).where(Message.id == message_id, Message.user_id == user.id))
    if not message or not message.audio:
        raise HTTPException(404)
    return Response(message.audio, media_type=message.mime, headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.get("/messages/{message_id}/reply-audio")
def reply_audio(message_id: int, user: CurrentUser, db: DB):
    data = db.scalar(select(ReplySpeech.audio).join(Message, Message.id == ReplySpeech.message_id)
                     .where(Message.id == message_id, Message.user_id == user.id, ReplySpeech.status == "done"))
    if not data:
        raise HTTPException(404)
    return Response(data, media_type=reply_audio_type, headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})
