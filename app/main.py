from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.routes import (
    admin,
    admin_feedback,
    admin_telemetry,
    auth,
    classrooms,
    feedback,
    packs,
    practice,
    puzzles,
    telemetry,
    users,
    word_lists,
)
from app.core.themes import DEFAULT_THEME, THEMES
from app.db.database import get_db
from app.db.seed import SEED_PUZZLES, SEED_WORDS
from app.services.grid_service import GridEntry, build_grid_data, puzzle_grid_data
from models import Level, Puzzle

BASE_DIR = Path(__file__).resolve().parents[1]
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

mimetypes.add_type("font/woff2", ".woff2")

app = FastAPI(title="CruciWord")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(admin.router, prefix="/api/admin", tags=["admin"])
app.include_router(admin_feedback.router, prefix="/api/admin", tags=["admin-feedback"], include_in_schema=False)
app.include_router(admin_telemetry.router, prefix="/api/admin", tags=["admin-telemetry"], include_in_schema=False)
app.include_router(feedback.router, prefix="/api", tags=["feedback"])
app.include_router(telemetry.router, prefix="/api", tags=["telemetry"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(practice.router, prefix="/api/users", tags=["practice"])
app.include_router(puzzles.router, prefix="/api/puzzles", tags=["puzzles"])
app.include_router(packs.router, prefix="/api/packs", tags=["packs"])
app.include_router(classrooms.router, prefix="/api/classrooms", tags=["classrooms"])
app.include_router(word_lists.router, prefix="/api", tags=["word-lists"])


@app.get("/sw.js", include_in_schema=False)
async def service_worker() -> Response:
    return FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/"},
    )


def _seed_preview_grid() -> dict[str, object]:
    """Construye la portada con la primera grilla semilla cuando no hay datos."""
    preview = SEED_PUZZLES[0]
    ordered = sorted(preview.words, key=lambda word: (word.row, word.col))
    synonym_hints = {
        (item.word, item.level): item.synonym_hint for item in SEED_WORDS
    }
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
            synonym_hint=synonym_hints.get((word.word, preview.level)),
            example=word.example,
        )
        for number, word in enumerate(ordered, start=1)
    ]
    return {**build_grid_data(preview.rows, preview.cols, entries), "puzzle_id": 1}


def _preview_grid(db: Session) -> dict[str, object]:
    """Carga la primera grilla A1 pública y usa la semilla como respaldo."""
    try:
        puzzle = db.scalar(
            select(Puzzle)
            .where(
                Puzzle.level == Level.A1,
                Puzzle.classroom_id.is_(None),
            )
            .order_by(Puzzle.id)
            .limit(1)
        )
        if puzzle is not None:
            return {**puzzle_grid_data(puzzle), "puzzle_id": puzzle.id}
    except (SQLAlchemyError, ValueError):
        db.rollback()
    return _seed_preview_grid()


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def index(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "themes": THEMES,
            "default_theme": DEFAULT_THEME,
            "preview_grid": _preview_grid(db),
        },
    )
