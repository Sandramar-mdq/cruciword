from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload, sessionmaker

from app.db.seed import SEED_LIBRARY, SEED_PUZZLES, seed
from app.services.grid_service import GridEntry, validate_grid_data
from models import Level, Puzzle, PuzzleDirection, PuzzleWord, Word


def test_seed_loads_words_and_puzzles_for_all_levels(
    test_env: tuple[object, sessionmaker[Session]],
) -> None:
    _, session_factory = test_env

    with session_factory() as db:
        result = seed(db)

    assert result.words_added == len(SEED_LIBRARY)
    assert result.puzzles_added == len(SEED_PUZZLES)


    with session_factory() as db:
        words = db.scalars(select(Word)).all()
        puzzles = db.scalars(
            select(Puzzle).options(selectinload(Puzzle.puzzle_words))
        ).all()
        puzzle_words = db.scalars(select(PuzzleWord)).all()

    assert len(words) == len(SEED_LIBRARY)
    assert len(puzzles) == len(SEED_PUZZLES)
    assert len(puzzle_words) == 43

    assert {getattr(word.level, "value", word.level) for word in words} == {
        level.value for level in Level
    }
    assert {getattr(puzzle.level, "value", puzzle.level) for puzzle in puzzles} == {
        level.value for level in Level
    }
    assert all(word.synonym_hint for word in words)
    assert all(word.definition_en for word in words)
    assert all(word.example for word in words)

    assert {puzzle.title for puzzle in puzzles} == {spec.title for spec in SEED_PUZZLES}
    assert all(puzzle.rows > 0 and puzzle.cols > 0 for puzzle in puzzles)
    assert all(puzzle.puzzle_words for puzzle in puzzles)
    assert all(word.word_id is not None for word in puzzle_words)
    assert all(word.answer and word.clue_text for word in puzzle_words)
    for puzzle in puzzles:
        keys = [
            (word.number, getattr(word.direction, "value", word.direction))
            for word in puzzle.puzzle_words
        ]
        assert len(keys) == len(set(keys))


def test_seed_is_idempotent(
    test_env: tuple[object, sessionmaker[Session]],
) -> None:
    _, session_factory = test_env

    with session_factory() as db:
        first = seed(db)
    with session_factory() as db:
        second = seed(db)

    assert first.words_skipped == 0
    assert first.puzzles_skipped == 0
    assert second.words_added == 0
    assert second.words_skipped == len(SEED_LIBRARY)
    assert second.puzzles_added == 0
    assert second.puzzles_skipped == len(SEED_PUZZLES)

    with session_factory() as db:
        assert len(db.scalars(select(Word)).all()) == len(SEED_LIBRARY)
        assert len(db.scalars(select(Puzzle)).all()) == len(SEED_PUZZLES)



def test_seed_repairs_missing_word_links_in_existing_puzzles(
    test_env: tuple[object, sessionmaker[Session]],
) -> None:
    _, session_factory = test_env

    with session_factory() as db:
        puzzle = Puzzle(
            title="Oportunidades y confianza",
            theme="Work",
            level=Level.B2,
            rows=5,
            cols=5,
        )
        db.add(puzzle)
        db.flush()
        db.add(
            PuzzleWord(
                puzzle_id=puzzle.id,
                answer="CONFIDENT",
                clue_text="Feeling sure about something.",
                static_hint="sure",
                audio_url=None,
                number=1,
                direction=PuzzleDirection.ACROSS,
                row=0,
                col=0,
            )
        )
        db.commit()

    with session_factory() as db:
        result = seed(db)

    assert result.words_linked == 1

    with session_factory() as db:
        stored = db.scalar(
            select(PuzzleWord).where(PuzzleWord.answer == "CONFIDENT")
        )
        assert stored is not None
        assert stored.word_id is not None
        assert stored.word is not None
        assert stored.word.example == "She feels confident about the exam."


def test_seed_puzzle_grids_are_coherent_and_linked_to_words() -> None:

    lexical_bank = {(word.word, word.level) for word in SEED_LIBRARY}


    for spec in SEED_PUZZLES:
        ordered = sorted(spec.words, key=lambda word: (word.row, word.col))
        entries = [
            GridEntry(
                answer=word.word,
                clue_text=word.clue_text,
                static_hint=word.static_hint,
                audio_url=None,
                number=number,
                direction=word.direction.value,
                row=word.row,
                col=word.col,
            )
            for number, word in enumerate(ordered, start=1)
        ]

        validate_grid_data(spec.rows, spec.cols, entries)
        assert all((word.word, spec.level) in lexical_bank for word in spec.words)
