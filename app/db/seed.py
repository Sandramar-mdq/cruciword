from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password, verify_password
from app.data.grids import GRID_SPECS
from app.db.database import SessionLocal
from models import Level, Puzzle, PuzzleDirection, PuzzleWord, User, UserRole, Word


@dataclass(frozen=True)
class SeedWord:
    word: str
    translation: str
    level: Level
    theme: str
    definition_en: str
    synonym_hint: str
    is_power: bool = False


@dataclass(frozen=True)
class SeedPuzzleWord:
    word: str
    clue_text: str
    static_hint: str
    row: int
    col: int
    direction: PuzzleDirection


@dataclass(frozen=True)
class SeedPuzzle:
    title: str
    theme: str
    level: Level
    rows: int
    cols: int
    words: tuple[SeedPuzzleWord, ...]


@dataclass(frozen=True)
class SeedResult:
    words_added: int
    words_skipped: int
    puzzles_added: int
    puzzles_skipped: int


SEED_WORDS: tuple[SeedWord, ...] = (
    SeedWord("APPLE", "manzana", Level.A1, "Daily life", "A round fruit that grows on a tree.", "red fruit"),
    SeedWord("BOOK", "libro", Level.A1, "Daily life", "A set of pages you read.", "read pages"),
    SeedWord("SUN", "sol", Level.A1, "Nature", "The bright star that gives light during the day.", "daylight star"),
    SeedWord("WATER", "agua", Level.A1, "Daily life", "A clear liquid people drink.", "clear drink"),
    SeedWord("CAT", "gato", Level.A1, "Animals", "A small animal that often lives with people.", "pet that meows"),
    SeedWord("BREAD", "pan", Level.A1, "Food", "A food made from flour and baked in an oven.", "loaf food"),
    SeedWord("CUP", "taza", Level.A1, "Daily life", "A small container with a handle that you drink from.", "drinking container"),
    SeedWord("HAND", "mano", Level.A1, "Body", "The part of your body at the end of your arm with five fingers.", "body part with fingers"),
    SeedWord("HOUSE", "casa", Level.A2, "Home", "A building where people live.", "home building"),
    SeedWord("FRIEND", "amigo", Level.A2, "People", "A person you like and trust.", "close pal"),
    SeedWord("CITY", "ciudad", Level.A2, "Places", "A large town with many people and streets.", "large town"),
    SeedWord("FOOD", "comida", Level.A2, "Daily life", "Things people eat to live and grow.", "things we eat"),
    SeedWord("TRAIN", "tren", Level.A2, "Transport", "A vehicle that travels on rails.", "rail vehicle"),
    SeedWord("JOURNEY", "viaje", Level.B1, "Travel", "The act of traveling from one place to another.", "trip"),
    SeedWord("MEMORY", "memoria", Level.B1, "Mind", "The ability to remember things.", "recall"),
    SeedWord("ADVICE", "consejo", Level.B1, "People", "A suggestion about what someone should do.", "suggestion"),
    SeedWord("MARKET", "mercado", Level.B1, "Places", "A place where people buy and sell things.", "shopping place"),
    SeedWord("WEATHER", "tiempo", Level.B1, "Nature", "The conditions of sun, rain, wind, or cold outside.", "outside conditions"),
    SeedWord("ACHIEVEMENT", "logro", Level.B2, "Work", "Something difficult that you succeed in doing.", "success"),
    SeedWord("PERSPECTIVE", "perspectiva", Level.B2, "Ideas", "A particular way of seeing or thinking about something.", "point of view"),
    SeedWord("RELIABLE", "fiable", Level.B2, "People", "Able to be trusted to work well.", "trustworthy"),
    SeedWord("CHALLENGE", "desafío", Level.B2, "Work", "A difficult task that tests your ability.", "test of skill", True),
    SeedWord("ESTIMATE", "estimar", Level.B2, "Work", "To guess an amount or value close to the real one.", "rough guess"),
    SeedWord("SOPHISTICATED", "sofisticado", Level.C1, "Ideas", "Having refined taste or complex, advanced qualities.", "refined"),
    SeedWord("NUANCE", "matiz", Level.C1, "Language", "A very small difference in meaning, feeling, or appearance.", "subtle difference", True),
    SeedWord("RESILIENT", "resiliente", Level.C1, "People", "Able to recover quickly after difficulties.", "able to bounce back", True),
    SeedWord("AMBIGUITY", "ambigüedad", Level.C1, "Language", "A situation with more than one possible meaning.", "unclear meaning"),
    SeedWord("CONCISE", "conciso", Level.C1, "Language", "Expressing a lot in few words.", "brief and clear"),
)


SEED_PUZZLES: tuple[SeedPuzzle, ...] = tuple(
    SeedPuzzle(
        spec.title,
        spec.theme,
        spec.level,
        spec.rows,
        spec.cols,
        tuple(
            SeedPuzzleWord(
                word.answer,
                word.clue_text,
                word.static_hint,
                word.row,
                word.col,
                PuzzleDirection(word.direction),
            )
            for word in spec.words
        ),
    )
    for spec in GRID_SPECS
)


def seed_admin(db: Session, email: str, password: str) -> bool:
    """Crea o actualiza la cuenta administradora configurada por entorno."""
    existing = db.scalar(select(User).where(User.email == email))
    if existing is None:
        db.add(
            User(
                email=email,
                hashed_password=hash_password(password),
                role=UserRole.ADMIN,
            )
        )
        return True

    current_role = getattr(existing.role, "value", existing.role)
    if current_role != UserRole.ADMIN.value or not verify_password(
        password, existing.hashed_password
    ):
        existing.role = UserRole.ADMIN
        existing.hashed_password = hash_password(password)
        return True
    return False


def seed(db: Session) -> SeedResult:
    """Carga palabras, crucigramas y el admin configurado sin duplicar registros."""
    words_added = 0
    words_skipped = 0
    puzzles_added = 0
    puzzles_skipped = 0

    try:
        for item in SEED_WORDS:
            existing = db.scalar(
                select(Word.id).where(
                    Word.word == item.word,
                    Word.level == item.level,
                )
            )
            if existing is not None:
                words_skipped += 1
                continue
            db.add(
                Word(
                    word=item.word,
                    translation=item.translation,
                    level=item.level,
                    theme=item.theme,
                    definition_en=item.definition_en,
                    synonym_hint=item.synonym_hint,
                    is_power=item.is_power,
                )
            )
            words_added += 1

        db.flush()
        word_ids = {
            (word.word.upper(), getattr(word.level, "value", word.level)): word.id
            for word in db.scalars(select(Word)).all()
        }

        for item in SEED_PUZZLES:
            existing = db.scalar(
                select(Puzzle.id).where(
                    Puzzle.title == item.title,
                    Puzzle.level == item.level,
                )
            )
            if existing is not None:
                puzzles_skipped += 1
                continue

            ordered_words = sorted(item.words, key=lambda word: (word.row, word.col))
            puzzle = Puzzle(
                title=item.title,
                theme=item.theme,
                level=item.level,
                rows=item.rows,
                cols=item.cols,
            )
            for number, word in enumerate(ordered_words, start=1):
                puzzle.puzzle_words.append(
                    PuzzleWord(
                        word_id=word_ids.get(
                            (
                                word.word.upper(),
                                getattr(item.level, "value", item.level),
                            )
                        ),
                        answer=word.word,
                        clue_text=word.clue_text,
                        static_hint=word.static_hint,
                        audio_url=None,
                        number=number,
                        direction=word.direction,
                        row=word.row,
                        col=word.col,
                    )
                )
            db.add(puzzle)
            puzzles_added += 1

        settings = get_settings()
        if settings.ADMIN_EMAIL and settings.ADMIN_PASSWORD:
            seed_admin(db, settings.ADMIN_EMAIL, settings.ADMIN_PASSWORD)

        db.commit()
    except Exception:
        db.rollback()
        raise

    return SeedResult(
        words_added=words_added,
        words_skipped=words_skipped,
        puzzles_added=puzzles_added,
        puzzles_skipped=puzzles_skipped,
    )


def main() -> None:
    """Punto de entrada para `python -m app.db.seed`."""
    db = SessionLocal()
    try:
        result = seed(db)
    finally:
        db.close()

    print(
        "Seed completado: "
        f"{result.words_added} palabras nuevas, {result.words_skipped} omitidas; "
        f"{result.puzzles_added} crucigramas nuevos, {result.puzzles_skipped} omitidos."
    )


if __name__ == "__main__":
    main()
