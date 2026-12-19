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
    example: str = ""


@dataclass(frozen=True)
class SeedPuzzleWord:
    word: str
    clue_text: str
    static_hint: str
    row: int
    col: int
    direction: PuzzleDirection
    example: str = ""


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
    words_updated: int = 0
    words_linked: int = 0


SEED_WORDS: tuple[SeedWord, ...] = (
    SeedWord("APPLE", "manzana", Level.A1, "Daily life", "A round fruit that grows on a tree.", "red fruit", example="I eat an apple after lunch."),
    SeedWord("BOOK", "libro", Level.A1, "Daily life", "A set of pages you read.", "read pages", example="I read a book at night."),
    SeedWord("SUN", "sol", Level.A1, "Nature", "The bright star that gives light during the day.", "daylight star", example="The sun is bright."),
    SeedWord("WATER", "agua", Level.A1, "Daily life", "A clear liquid people drink.", "clear drink", example="I drink water after lunch."),
    SeedWord("CAT", "gato", Level.A1, "Animals", "A small animal that often lives with people.", "pet that meows", example="The cat sleeps on my bed."),
    SeedWord("BREAD", "pan", Level.A1, "Food", "A food made from flour and baked in an oven.", "loaf food", example="I buy fresh bread."),
    SeedWord("CUP", "taza", Level.A1, "Daily life", "A small container with a handle that you drink from.", "drinking container", example="I drink tea from a cup."),
    SeedWord("HAND", "mano", Level.A1, "Body", "The part of your body at the end of your arm with five fingers.", "body part with fingers", example="My hand is cold."),
    SeedWord("HOUSE", "casa", Level.A2, "Home", "A building where people live.", "home building", example="We live in a small house."),
    SeedWord("FRIEND", "amigo", Level.A2, "People", "A person you like and trust.", "close pal", example="My friend helps me study."),
    SeedWord("CITY", "ciudad", Level.A2, "Places", "A large town with many people and streets.", "large town", example="The city is busy."),
    SeedWord("FOOD", "comida", Level.A2, "Daily life", "Things people eat to live and grow.", "things we eat", example="Good food gives me energy."),
    SeedWord("TRAIN", "tren", Level.A2, "Transport", "A vehicle that travels on rails.", "rail vehicle", example="The train is fast."),
    SeedWord("JOURNEY", "viaje", Level.B1, "Travel", "The act of traveling from one place to another.", "trip", example="The journey takes two hours."),
    SeedWord("MEMORY", "memoria", Level.B1, "Mind", "The ability to remember things.", "recall", example="I have a good memory for names."),
    SeedWord("ADVICE", "consejo", Level.B1, "People", "A suggestion about what someone should do.", "suggestion", example="She gave me good advice."),
    SeedWord("MARKET", "mercado", Level.B1, "Places", "A place where people buy and sell things.", "shopping place", example="We buy fruit at the market."),
    SeedWord("WEATHER", "tiempo", Level.B1, "Nature", "The conditions of sun, rain, wind, or cold outside.", "outside conditions", example="The weather is cold today."),
    SeedWord("ACHIEVEMENT", "logro", Level.B2, "Work", "Something difficult that you succeed in doing.", "success", example="Finishing the course was a real achievement."),
    SeedWord("PERSPECTIVE", "perspectiva", Level.B2, "Ideas", "A particular way of seeing or thinking about something.", "point of view", example="Try to see it from my perspective."),
    SeedWord("RELIABLE", "fiable", Level.B2, "People", "Able to be trusted to work well.", "trustworthy", example="She is a reliable teammate."),
    SeedWord("CHALLENGE", "desafío", Level.B2, "Work", "A difficult task that tests your ability.", "test of skill", True, example="This task is a real challenge."),
    SeedWord("ESTIMATE", "estimar", Level.B2, "Work", "To guess an amount or value close to the real one.", "rough guess", example="Can you estimate the cost?"),
    SeedWord("SOPHISTICATED", "sofisticado", Level.C1, "Ideas", "Having refined taste or complex, advanced qualities.", "refined", example="Her sophisticated style impressed the critic."),
    SeedWord("NUANCE", "matiz", Level.C1, "Language", "A very small difference in meaning, feeling, or appearance.", "subtle difference", True, example="The nuance of the word matters."),
    SeedWord("RESILIENT", "resiliente", Level.C1, "People", "Able to recover quickly after difficulties.", "able to bounce back", True, example="He is resilient after every setback."),
    SeedWord("AMBIGUITY", "ambigüedad", Level.C1, "Language", "A situation with more than one possible meaning.", "unclear meaning", example="The ambiguity of the sentence confused us."),
    SeedWord("CONCISE", "conciso", Level.C1, "Language", "Expressing a lot in few words.", "brief and clear", example="Her answer was concise."),
)

GRID_WORD_TRANSLATIONS: dict[str, str] = {
    "ACHIEVEMENT": "logro",
    "AMBIGUITY": "ambigüedad",
    "APPLE": "manzana",
    "BOOK": "libro",
    "BREAD": "pan",
    "CAT": "gato",
    "CONCISE": "conciso",
    "CONFIDENT": "seguro de sí",
    "CUP": "taza",
    "DINNER": "cena",
    "ESTIMATE": "estimar",
    "FOOD": "comida",
    "FRIEND": "amigo",
    "GUITAR": "guitarra",
    "HAND": "mano",
    "HOLIDAY": "vacaciones",
    "HOUSE": "casa",
    "IMPROVEMENT": "mejora",
    "INDEPENDENT": "independiente",
    "JOURNEY": "viaje",
    "MARKET": "mercado",
    "MEMORY": "memoria",
    "METAPHOR": "metáfora",
    "MORNING": "mañana",
    "NUANCE": "matiz",
    "OPPORTUNITY": "oportunidad",
    "PERSPECTIVE": "perspectiva",
    "RELIABLE": "fiable",
    "RESILIENT": "resiliente",
    "SOPHISTICATED": "sofisticado",
    "WEATHER": "tiempo",
}


def _grid_seed_words() -> tuple[SeedWord, ...]:
    items: dict[tuple[str, Level], SeedWord] = {}
    for spec in GRID_SPECS:
        for word in spec.words:
            key = (word.answer.upper(), spec.level)
            if key in items:
                continue
            items[key] = SeedWord(
                word=word.answer,
                translation=GRID_WORD_TRANSLATIONS.get(
                    word.answer, word.answer.lower()
                ),
                level=spec.level,
                theme=spec.theme,
                definition_en=word.clue_text,
                synonym_hint=word.static_hint,
                example=word.example,
            )
    return tuple(items.values())


GRID_WORDS: tuple[SeedWord, ...] = _grid_seed_words()
_seed_library: dict[tuple[str, Level], SeedWord] = {
    (item.word.upper(), item.level): item for item in GRID_WORDS
}
_seed_library.update(
    {(item.word.upper(), item.level): item for item in SEED_WORDS}
)
SEED_LIBRARY: tuple[SeedWord, ...] = tuple(_seed_library.values())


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
                word.example,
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
    words_updated = 0
    words_linked = 0
    puzzles_added = 0
    puzzles_skipped = 0

    try:
        for item in SEED_LIBRARY:
            existing = db.scalar(
                select(Word).where(
                    Word.word == item.word,
                    Word.level == item.level,
                )
            )
            if existing is not None:
                words_skipped += 1
                if not (existing.example or "").strip() and item.example.strip():
                    existing.example = item.example
                    words_updated += 1
                continue
            db.add(
                Word(
                    word=item.word,
                    translation=item.translation,
                    level=item.level,
                    theme=item.theme,
                    definition_en=item.definition_en,
                    synonym_hint=item.synonym_hint,
                    example=item.example or None,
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
            level_value = getattr(item.level, "value", item.level)
            if existing is not None:
                puzzles_skipped += 1
                for stored_word in db.scalars(
                    select(PuzzleWord).where(PuzzleWord.puzzle_id == existing)
                ).all():
                    if stored_word.word_id is not None:
                        continue
                    stored_word.word_id = word_ids.get(
                        (stored_word.answer.upper(), level_value)
                    )
                    if stored_word.word_id is not None:
                        words_linked += 1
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
        words_updated=words_updated,
        words_linked=words_linked,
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
        f"{result.words_added} palabras nuevas, {result.words_skipped} omitidas, "
        f"{result.words_updated} ejemplos actualizados, "
        f"{result.words_linked} enlaces reparados; "
        f"{result.puzzles_added} crucigramas nuevos, {result.puzzles_skipped} omitidos."
    )


if __name__ == "__main__":
    main()
