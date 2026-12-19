from __future__ import annotations

from datetime import datetime
from string import ascii_uppercase
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator


class WordSummary(BaseModel):
    """Palabra pública del banco léxico propio."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    word: str
    translation: str
    level: Literal["A1", "A2", "B1", "B2", "C1"]
    theme: str
    definition_en: str
    synonym_hint: str | None
    example: str | None = None
    is_power: bool


class WordInput(BaseModel):
    """Palabra nueva que el docente desea sumar a su lista (contrato 5 columnas)."""

    model_config = ConfigDict(populate_by_name=True)

    word: str = Field(min_length=2, max_length=80)
    translation: str = Field(min_length=1, max_length=160)
    level: Literal["A1", "A2", "B1", "B2", "C1"] = "A1"
    theme: str = Field(min_length=1, max_length=60)
    definition_en: str = Field(min_length=1, max_length=1000)
    synonym_hint: str | None = Field(
        default=None,
        max_length=120,
        validation_alias=AliasChoices("synonym_hint", "hint"),
    )
    example: str | None = Field(default=None, max_length=500)
    is_power: bool = False

    @field_validator("word")
    @classmethod
    def normalize_word(cls, value: str) -> str:
        """Normaliza la palabra y exige letras A-Z compatibles con la grilla."""
        cleaned = value.strip().upper()
        if not 2 <= len(cleaned) <= 15:
            raise ValueError("La palabra debe tener entre 2 y 15 letras.")
        if any(character not in ascii_uppercase for character in cleaned):
            raise ValueError("La palabra solo puede usar letras A-Z, sin espacios ni acentos.")
        return cleaned

    @field_validator("translation", "theme", "definition_en")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        """Quita espacios sobrantes en los textos obligatorios."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Este campo no puede quedar vacío.")
        return cleaned

    @field_validator("example", "synonym_hint")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        """Normaliza pistas y oraciones opcionales sin exigirlas."""
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class WordListCreate(BaseModel):
    """Lista docente con palabras existentes o creadas en el momento."""

    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    word_ids: list[int] = Field(default_factory=list)
    words: list[WordInput] = Field(default_factory=list)

    @field_validator("word_ids")
    @classmethod
    def dedupe_word_ids(cls, value: list[int]) -> list[int]:
        """Conserva el orden original pero elimina IDs repetidos."""
        return list(dict.fromkeys(value))

    @field_validator("words")
    @classmethod
    def dedupe_words(cls, value: list[WordInput]) -> list[WordInput]:
        """Evita repetir la misma palabra y nivel dentro del pedido."""
        seen: set[tuple[str, str]] = set()
        unique: list[WordInput] = []
        for item in value:
            key = (item.word, item.level)
            if key not in seen:
                seen.add(key)
                unique.append(item)
        return unique

class AdminWordListCreate(WordListCreate):
    """Lista global de vocabulario creada por administración."""


class WordListUpdate(BaseModel):
    """Cambios parciales de una lista docente."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    word_ids: list[int] | None = None
    words: list[WordInput] | None = None

    @field_validator("word_ids")
    @classmethod
    def dedupe_optional_word_ids(cls, value: list[int] | None) -> list[int] | None:
        """Conserva el orden original pero elimina IDs repetidos."""
        return None if value is None else list(dict.fromkeys(value))

    @field_validator("words")
    @classmethod
    def dedupe_optional_words(cls, value: list[WordInput] | None) -> list[WordInput] | None:
        """Evita repetir la misma palabra y nivel dentro del pedido."""
        if value is None:
            return None
        seen: set[tuple[str, str]] = set()
        unique: list[WordInput] = []
        for item in value:
            key = (item.word, item.level)
            if key not in seen:
                seen.add(key)
                unique.append(item)
        return unique

class AdminWordListUpdate(WordListUpdate):
    """Cambios parciales de una lista global de administración."""


class WordListSummary(BaseModel):
    """Resumen de lista para catálogo docente y tarjetas de aula."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    classroom_id: int | None
    teacher_id: int
    created_at: datetime
    word_count: int


class AssignedWordListResponse(WordListSummary):
    """Lista asignada a un aula con fecha de asignación."""

    assigned_at: datetime


class WordListAssignmentCreate(BaseModel):
    """Una o varias listas existentes para asignar a un aula."""

    word_list_ids: list[int] = Field(min_length=1)

    @field_validator("word_list_ids")
    @classmethod
    def dedupe_word_list_ids(cls, value: list[int]) -> list[int]:
        """Conserva el orden original pero elimina IDs repetidos."""
        return list(dict.fromkeys(value))


class WordListResponse(BaseModel):
    """Lista personalizada visible por docente y alumnos vinculados."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    classroom_id: int | None
    teacher_id: int
    created_at: datetime
    words: list[WordSummary]
