from __future__ import annotations

import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.schemas.word_list import WordListResponse, WordListSummary, WordSummary
from app.services.grid_generator import GridGenerationError, generate_puzzle
from models import (
    Level,
    Puzzle,
    PuzzleDirection,
    PuzzleWord,
    Word,
    WordList,
    classroom_word_lists,
)

GLOBAL_MAX_WORDS = 5
LIST_TITLE_SUFFIX_PATTERN = re.compile(r"\(lista\s+(\d+)\)(?:\s*#\d+)?\s*$", re.IGNORECASE)


def list_title_pattern(word_list_id: int) -> re.Pattern[str]:
    return re.compile(rf"\(lista\s+{word_list_id}\)(?:\s*#\d+)?\s*$", re.IGNORECASE)


def list_id_from_puzzle_title(title: str) -> int | None:
    match = LIST_TITLE_SUFFIX_PATTERN.search((title or "").strip())
    return int(match.group(1)) if match else None


def resolve_or_create_words(
    db: Session,
    word_ids: list[int],
    word_inputs: list[Any],
) -> list[Word]:
    """Resuelve/crea palabras y actualiza metadatos de coincidencias por texto+nivel."""
    resolved: list[Word] = []
    seen: set[int] = set()
    if word_ids:
        found = {
            word.id: word
            for word in db.scalars(select(Word).where(Word.id.in_(word_ids))).all()
        }
        missing = [word_id for word_id in word_ids if word_id not in found]
        if missing:
            raise LookupError(missing)
        for word_id in word_ids:
            word = found[word_id]
            if word.id not in seen:
                seen.add(word.id)
                resolved.append(word)

    for payload in word_inputs:
        level = Level(payload.level)
        word = db.scalar(
            select(Word).where(
                Word.word == payload.word,
                Word.level == level,
            )
        )
        if word is None:
            word = Word(
                word=payload.word,
                translation=payload.translation,
                level=level,
                theme=payload.theme,
                definition_en=payload.definition_en,
                synonym_hint=payload.synonym_hint,
                example=payload.example,
                is_power=payload.is_power,
            )
            db.add(word)
            db.flush()
        else:
            word.translation = payload.translation
            word.theme = payload.theme
            word.definition_en = payload.definition_en
            word.synonym_hint = payload.synonym_hint
            word.example = payload.example
            word.is_power = payload.is_power
        if word.id not in seen:
            seen.add(word.id)
            resolved.append(word)
    return resolved


def to_word_summary(word: Word) -> WordSummary:
    return WordSummary(
        id=word.id,
        word=word.word,
        translation=word.translation,
        level=getattr(word.level, "value", word.level),
        theme=word.theme,
        definition_en=word.definition_en,
        synonym_hint=word.synonym_hint,
        example=word.example,
        is_power=word.is_power,
    )


def to_word_list_summary(word_list: WordList) -> WordListSummary:
    return WordListSummary(
        id=word_list.id,
        name=word_list.name,
        description=word_list.description,
        classroom_id=word_list.classroom_id,
        teacher_id=word_list.teacher_id,
        created_at=word_list.created_at,
        word_count=len(word_list.words),
    )


def to_word_list_response(word_list: WordList) -> WordListResponse:
    return WordListResponse(
        id=word_list.id,
        name=word_list.name,
        description=word_list.description,
        classroom_id=word_list.classroom_id,
        teacher_id=word_list.teacher_id,
        created_at=word_list.created_at,
        words=[
            to_word_summary(word)
            for word in sorted(word_list.words, key=lambda word: word.id)
        ],
    )


def generation_words(word_list: WordList, *, max_words: int | None = None) -> list[Word]:
    words = list(word_list.words or [])
    if max_words is None:
        return words
    return words[:max_words]


def sync_puzzles_for_word_list(
    db: Session,
    word_list: WordList,
    *,
    classroom_id_scope: int | None = None,
    only_global: bool = False,
    max_words: int | None = None,
) -> None:
    """Regenera o limpia snapshots stale de puzzles ligados a una lista."""
    pattern = list_title_pattern(word_list.id)
    query = select(Puzzle)
    if only_global:
        query = query.where(Puzzle.classroom_id.is_(None))
    else:
        query = query.where(Puzzle.classroom_id == classroom_id_scope)
    puzzles = db.scalars(query.order_by(Puzzle.id)).all()
    puzzles = [puzzle for puzzle in puzzles if pattern.search((puzzle.title or "").strip())]
    if not puzzles:
        return
    try:
        generated = generate_puzzle(generation_words(word_list, max_words=max_words))
    except GridGenerationError:
        generated = None

    for puzzle in puzzles:
        db.query(PuzzleWord).filter(PuzzleWord.puzzle_id == puzzle.id).delete(
            synchronize_session=False
        )
        puzzle.puzzle_words.clear()
        db.flush()
        if generated is None:
            continue
        puzzle.theme = generated.theme
        puzzle.level = generated.level
        puzzle.rows = generated.rows
        puzzle.cols = generated.cols
        for entry in generated.entries:
            db.add(
                PuzzleWord(
                    puzzle_id=puzzle.id,
                    word_id=entry.word_id,
                    answer=entry.answer,
                    clue_text=entry.clue_text,
                    static_hint=entry.static_hint,
                    audio_url=None,
                    number=entry.number,
                    direction=PuzzleDirection(entry.direction),
                    row=entry.row,
                    col=entry.col,
                )
            )


def resync_stale_classroom_list_puzzle(db: Session, puzzle: Puzzle) -> bool:
    """Recorta y resincroniza un puzzle de lista de aula que supera el tope de palabras."""
    if puzzle.classroom_id is None or len(puzzle.puzzle_words) <= GLOBAL_MAX_WORDS:
        return False
    list_id = list_id_from_puzzle_title(puzzle.title or "")
    if list_id is None:
        return False
    word_list = db.get(WordList, list_id)
    if word_list is None:
        return False
    if word_list.classroom_id != puzzle.classroom_id:
        assigned = db.scalar(
            select(classroom_word_lists.c.word_list_id).where(
                classroom_word_lists.c.classroom_id == puzzle.classroom_id,
                classroom_word_lists.c.word_list_id == list_id,
            )
        )
        if assigned is None:
            return False
    sync_puzzles_for_word_list(
        db,
        word_list,
        classroom_id_scope=puzzle.classroom_id,
        max_words=GLOBAL_MAX_WORDS,
    )
    db.flush()
    db.refresh(puzzle)
    return True
