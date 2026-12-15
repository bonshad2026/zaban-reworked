import os
from pathlib import Path

from sqlalchemy import JSON, ForeignKey, LargeBinary, String, Text, create_engine, or_, and_
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

default_db = Path(__file__).resolve().parents[1] / "zaban.sqlite3"
engine = create_engine(os.getenv("DATABASE_URL", f"sqlite:///{default_db.as_posix()}"), pool_pre_ping=True)
Session = sessionmaker(engine)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))


class LoginSession(Base):
    __tablename__ = "login_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires: Mapped[int]


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    text: Mapped[str | None] = mapped_column(Text)
    mime: Mapped[str | None] = mapped_column(String(40))
    audio: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    transcription: Mapped["Transcription | None"] = relationship(lazy="joined")
    reply: Mapped["AIReply | None"] = relationship(lazy="joined")


class AIReply(Base):
    __tablename__ = "ai_replies"
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id"), primary_key=True)
    status: Mapped[str] = mapped_column(String(12), index=True)
    text: Mapped[str | None] = mapped_column(Text)
    speech: Mapped["ReplySpeech | None"] = relationship(lazy="joined")


class ConversationSession(Base):
    __tablename__ = "conversation_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    started_at: Mapped[float]
    ends_at: Mapped[float] = mapped_column(index=True)
    status: Mapped[str] = mapped_column(String(12), default="pending")
    report: Mapped[dict | None] = mapped_column(JSON)
    voice_clock: Mapped["ConversationVoiceClock | None"] = relationship(lazy="joined")

    @classmethod
    def open_at(cls, now):
        return or_(
            cls.voice_clock.has(ConversationVoiceClock.used_ms < ConversationVoiceClock.limit_ms),
            and_(~cls.voice_clock.has(), cls.ends_at > now),
        )


class ConversationVoiceClock(Base):
    __tablename__ = "conversation_voice_clocks"
    session_id: Mapped[int] = mapped_column(ForeignKey("conversation_sessions.id"), primary_key=True)
    limit_ms: Mapped[int]
    used_ms: Mapped[int] = mapped_column(default=0)


class SessionMessage(Base):
    __tablename__ = "conversation_messages"
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id"), primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("conversation_sessions.id"), index=True)


class ReplySpeech(Base):
    __tablename__ = "reply_speech"
    message_id: Mapped[int] = mapped_column(ForeignKey("ai_replies.message_id"), primary_key=True)
    status: Mapped[str] = mapped_column(String(12), index=True)
    audio: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)


class Transcription(Base):
    __tablename__ = "transcriptions"
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id"), primary_key=True)
    status: Mapped[str] = mapped_column(String(12), index=True)
    text: Mapped[str | None] = mapped_column(Text)
    words: Mapped[list[dict] | None] = mapped_column(JSON)
