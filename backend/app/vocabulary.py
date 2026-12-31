from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from context import VOCABULARY_CATEGORIES
from .db import OxfordItem, User, UserVocabulary, UserVocabularySelection


def select_new_words(db: Session, user: User, count: int) -> list[OxfordItem]:
    selection = db.get(UserVocabularySelection, user.id)
    start = (VOCABULARY_CATEGORIES.index(selection.last_topic) + 1) % len(VOCABULARY_CATEGORIES) if selection else 0
    topics = VOCABULARY_CATEGORIES[start:] + VOCABULARY_CATEGORIES[:start]
    seen = select(UserVocabulary.oxford_item_id).where(UserVocabulary.user_id == user.id)
    candidates = {
        topic: iter(db.scalars(
            select(OxfordItem).where(
                OxfordItem.item_type == "word",
                OxfordItem.level == user.language_level,
                OxfordItem.topic == topic,
                OxfordItem.id.not_in(seen),
            ).order_by(OxfordItem.id).limit(count)
        ).all())
        for topic in topics
    }
    selected = []
    while len(selected) < count and candidates:
        for topic in list(candidates):
            word = next(candidates[topic], None)
            if word is None:
                del candidates[topic]
            else:
                selected.append(word)
                if len(selected) == count:
                    break
    return selected


def mark_word_seen(db: Session, user: User, word: OxfordItem) -> None:
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgres_insert
    statement = insert(UserVocabulary).values(user_id=user.id, oxford_item_id=word.id, status="new")
    created = db.execute(statement.on_conflict_do_nothing().returning(UserVocabulary.oxford_item_id)).scalar_one_or_none()
    if created is not None:
        statement = insert(UserVocabularySelection).values(user_id=user.id, last_topic=word.topic)
        db.execute(statement.on_conflict_do_update(
            index_elements=[UserVocabularySelection.user_id],
            set_={"last_topic": statement.excluded.last_topic},
        ))
    db.commit()
