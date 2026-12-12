from __future__ import annotations

import secrets

JOIN_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
MAX_CODE_ATTEMPTS = 10
# El tope docente cuenta solo aulas activas: archivar una libera un lugar.
MAX_ACTIVE_CLASSROOMS_PER_TEACHER = 5
MAX_STUDENTS_PER_CLASSROOM = 10


def generate_join_code(length: int = 6) -> str:
    """Genera un código corto, alfanumérico y fácil de dictar."""
    if length < 1:
        raise ValueError("La longitud del código debe ser positiva.")
    return "".join(secrets.choice(JOIN_CODE_ALPHABET) for _ in range(length))


def normalize_join_code(value: str) -> str:
    """Normaliza un código escrito por una persona."""
    return value.strip().upper()
