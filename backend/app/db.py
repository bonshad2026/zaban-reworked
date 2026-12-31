import os
from datetime import datetime
from pathlib import Path

from sqlalchemy import JSON, CheckConstraint, DateTime, Double, ForeignKey, LargeBinary, String, Text, create_engine, func, or_, and_
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker, validates

from context import CEFR_LEVELS, OXFORD_GRAMMATICAL_ROLES, OXFORD_ITEM_TYPES, OXFORD_SOURCES, VOCABULARY_CATEGORIES


def allowed_values(column, values):
    return f"{column} IN ({', '.join(repr(value) for value in values)})"

default_db = Path(__file__).resolve().parents[1] / "zaban.sqlite3"
url = make_url(os.getenv("DATABASE_URL", f"sqlite:///{default_db.as_posix()}"))
if url.drivername in ("postgres", "postgresql"):
    url = url.set(drivername="postgresql+psycopg")
engine = create_engine(url, pool_pre_ping=True, hide_parameters=True)
Session = sessionmaker(engine)


class Base(DeclarativeBase):
    pass


class OxfordItem(Base):
    __tablename__ = "oxford_items"
    __table_args__ = (
        CheckConstraint(allowed_values("item_type", OXFORD_ITEM_TYPES), name="ck_lexical_items_type"),
        CheckConstraint(allowed_values("grammatical_role", OXFORD_GRAMMATICAL_ROLES), name="ck_lexical_items_grammatical_role"),
        CheckConstraint(allowed_values("level", CEFR_LEVELS), name="ck_lexical_items_level"),
        CheckConstraint(allowed_values("source", OXFORD_SOURCES), name="ck_lexical_items_source"),
        CheckConstraint(allowed_values("topic", VOCABULARY_CATEGORIES), name="ck_oxford_items_topic"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    value: Mapped[str] = mapped_column(Text)
    item_type: Mapped[str] = mapped_column(String(12))
    grammatical_role: Mapped[str | None] = mapped_column(String(20))
    level: Mapped[str | None] = mapped_column(String(2))
    source: Mapped[str] = mapped_column(String(24))
    pronunciation_uk: Mapped[str | None] = mapped_column(Text)
    pronunciation_us: Mapped[str | None] = mapped_column(Text)
    senses: Mapped[list | None] = mapped_column(JSON)
    examples: Mapped[list | None] = mapped_column(JSON)
    collocations: Mapped[list | None] = mapped_column(JSON)
    word_family: Mapped[list | None] = mapped_column(JSON)
    synonyms: Mapped[list | None] = mapped_column(JSON)
    antonyms: Mapped[list | None] = mapped_column(JSON)
    learning_tip: Mapped[str | None] = mapped_column(Text)
    topic: Mapped[str | None] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(Text)

    @validates("topic")
    def validate_topic(self, key, value):
        if value is not None and value not in VOCABULARY_CATEGORIES:
            raise ValueError(f"Unknown vocabulary category: {value}")
        return value


class CommunicationTopic(Base):
    __tablename__ = "communication_topics"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    title_fa: Mapped[str] = mapped_column(Text)


class CommunicationSubtopic(Base):
    __tablename__ = "communication_subtopics"
    id: Mapped[int] = mapped_column(primary_key=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("communication_topics.id"), index=True)
    title: Mapped[str] = mapped_column(Text)
    title_fa: Mapped[str | None] = mapped_column(Text)
    categories: Mapped[list[str]] = mapped_column(JSON)

    @validates("categories")
    def validate_categories(self, key, value):
        if not isinstance(value, list) or any(category not in VOCABULARY_CATEGORIES for category in value):
            raise ValueError("Categories must be a list of known vocabulary categories")
        return value


def initialize():
    with engine.begin() as connection:
        postgres = connection.dialect.name == "postgresql"
        if postgres:
            connection.exec_driver_sql("SELECT pg_advisory_xact_lock(767534001)")
        else:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
        Base.metadata.create_all(connection)
        for table, name, sql_type in (
            ("communication_subtopics", "title_fa", "TEXT"),
            ("oxford_items", "pronunciation_uk", "TEXT"),
            ("oxford_items", "pronunciation_us", "TEXT"),
            ("oxford_items", "senses", "JSON"),
            ("oxford_items", "examples", "JSON"),
            ("oxford_items", "collocations", "JSON"),
            ("oxford_items", "word_family", "JSON"),
            ("oxford_items", "synonyms", "JSON"),
            ("oxford_items", "antonyms", "JSON"),
            ("oxford_items", "learning_tip", "TEXT"),
            ("oxford_items", "topic", f"VARCHAR(20) CHECK ({allowed_values('topic', VOCABULARY_CATEGORIES)})"),
            ("oxford_items", "note", "TEXT"),
            ("users", "language_level", "VARCHAR(2)"),
            ("conversation_sessions", "language_level", "VARCHAR(2)"),
            ("conversation_sessions", "topic", "VARCHAR(120)"),
            ("messages", "kind", "VARCHAR(12)"),
            ("ai_replies", "assessment", "JSON"),
            ("ai_replies", "raw_response", "TEXT"),
            ("transcriptions", "claim_until", "DOUBLE PRECISION"),
            ("transcriptions", "segments", "JSON"),
        ):
            if postgres:
                connection.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {name} {sql_type}")
            elif not any(column[1] == name for column in connection.exec_driver_sql(f"PRAGMA table_info({table})")):
                connection.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}")


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    language_level: Mapped[str | None] = mapped_column(String(2))


class UserVocabulary(Base):
    __tablename__ = "user_vocabulary"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    oxford_item_id: Mapped[int] = mapped_column(ForeignKey("oxford_items.id"), primary_key=True)
    status: Mapped[str] = mapped_column(String(20), server_default="new")
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())


class UserVocabularySelection(Base):
    __tablename__ = "user_vocabulary_selection"
    __table_args__ = (
        CheckConstraint(allowed_values("last_topic", VOCABULARY_CATEGORIES), name="ck_user_vocabulary_selection_topic"),
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    last_topic: Mapped[str] = mapped_column(String(20))


class CommunicationProgress(Base):
    __tablename__ = "communication_progress"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    subtopic_id: Mapped[int] = mapped_column(ForeignKey("communication_subtopics.id"), primary_key=True)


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
    kind: Mapped[str | None] = mapped_column(String(12))
    mime: Mapped[str | None] = mapped_column(String(40))
    audio: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    transcription: Mapped["Transcription | None"] = relationship(lazy="joined")
    reply: Mapped["AIReply | None"] = relationship(lazy="joined")


class AIReply(Base):
    __tablename__ = "ai_replies"
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id"), primary_key=True)
    status: Mapped[str] = mapped_column(String(12), index=True)
    text: Mapped[str | None] = mapped_column(Text)
    assessment: Mapped[list[dict] | None] = mapped_column(JSON)
    raw_response: Mapped[str | None] = mapped_column(Text)
    speech: Mapped["ReplySpeech | None"] = relationship(lazy="joined")


class ConversationSession(Base):
    __tablename__ = "conversation_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    started_at: Mapped[float]
    ends_at: Mapped[float] = mapped_column(index=True)
    status: Mapped[str] = mapped_column(String(12), default="pending")
    report: Mapped[dict | None] = mapped_column(JSON)
    language_level: Mapped[str | None] = mapped_column(String(2))
    topic: Mapped[str | None] = mapped_column(String(120))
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
    segments: Mapped[list[dict] | None] = mapped_column(JSON)
    claim_until: Mapped[float | None] = mapped_column(Double)
