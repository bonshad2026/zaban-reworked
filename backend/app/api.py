import hashlib
import os
import secrets
import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from .db import AIReply, LoginSession, Message, ReplySpeech, Session, Transcription, User
from .tts import media_type as reply_audio_type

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


@router.get("/messages")
def messages(user: CurrentUser, db: DB):
    query = select(Message).where(Message.user_id == user.id).order_by(Message.id.desc()).limit(100)
    return [show(message) for message in reversed(db.scalars(query).all())]


@router.post("/messages", status_code=201)
def send_text(body: TextMessage, user: CurrentUser, db: DB):
    if not (content := body.text.strip()):
        raise HTTPException(422)
    message = Message(user_id=user.id, text=content, reply=AIReply(status="pending"))
    db.add(message)
    db.commit()
    return show(message)


@router.post("/messages/audio", status_code=201)
async def send_audio(request: Request, user: CurrentUser, db: DB):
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
    message = Message(user_id=user.id, mime=mime, audio=bytes(data), transcription=Transcription(status="pending"), reply=AIReply(status="pending"))
    db.add(message)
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
