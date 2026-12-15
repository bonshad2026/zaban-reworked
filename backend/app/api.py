import hashlib
import os
import secrets
import subprocess
import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from pwdlib import PasswordHash
from sqlalchemy import select, update
from sqlalchemy.orm import Session as OrmSession, object_session

from .db import AIReply, ConversationSession, ConversationVoiceClock, LoginSession, Message, ReplySpeech, Session, SessionMessage, Transcription, User
from .speech import decode_audio
from .evaluation import closing_reply_pending
from .tts import media_type as reply_audio_type

router = APIRouter(prefix="/api")
passwords = PasswordHash.recommended()
dummy_hash = passwords.hash(secrets.token_hex(32))
cookie_name = "zaban_rework_session"
session_seconds = 8 * 60 * 60
audio_limit = 8 * 1024 * 1024
audio_types = {"audio/webm", "audio/mp4", "audio/ogg", "audio/wav", "audio/mpeg", "audio/aac"}
voice_budget_ms = 60_000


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
    return {"username": user.username}


@router.get("/me")
def me(user: CurrentUser):
    return {"username": user.username}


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
        "id": message.id, "text": message.text,
        "audio_url": f"/api/messages/{message.id}/audio" if message.mime else None,
        "reply": {
            "status": "pending" if audio_pending or reply.status == "processing" else reply.status,
            "text": None if audio_pending else reply.text,
            "audio_status": ("pending" if speech.status == "processing" else speech.status) if speech else None,
            "audio_url": f"/api/messages/{message.id}/reply-audio" if speech and speech.status == "done" else None,
        } if reply else None,
        "transcription": {
            "status": "pending" if transcription.status == "processing" else transcription.status,
            "text": transcription.text, "words": transcription.words,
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
            "server_now": now, "voice_remaining_ms": remaining if clock else None,
            "status": "active" if remaining else "waiting_reply" if waiting else session.status, "report": session.report}


@router.get("/conversations/current")
def current_conversation(user: CurrentUser, db: DB):
    session = db.scalar(select(ConversationSession).where(ConversationSession.user_id == user.id)
                        .order_by(ConversationSession.id.desc()).limit(1))
    return show_session(session) if session else None


@router.post("/conversations", status_code=201)
def start_conversation(user: CurrentUser, db: DB):
    db.execute(update(User).where(User.id == user.id).values(id=User.id))
    now = time.time()
    session = db.scalar(select(ConversationSession).where(ConversationSession.user_id == user.id, ConversationSession.open_at(now)))
    if not session:
        session = ConversationSession(user_id=user.id, started_at=now, ends_at=now,
                                      voice_clock=ConversationVoiceClock(limit_ms=voice_budget_ms))
        db.add(session)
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
                        .where(ConversationSession.id == session_id, ConversationSession.status == "failed",
                               ~ConversationSession.open_at(time.time()))
                        .values(status="pending", report=None).returning(ConversationSession.id))
    if changed is None:
        raise HTTPException(409)
    db.commit()
    return show_session(session)


@router.get("/messages")
def messages(session_id: int, user: CurrentUser, db: DB):
    owned_session(session_id, user, db)
    query = (select(Message).join(SessionMessage, SessionMessage.message_id == Message.id)
             .where(SessionMessage.session_id == session_id, Message.user_id == user.id).order_by(Message.id))
    return [show(message) for message in db.scalars(query)]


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
