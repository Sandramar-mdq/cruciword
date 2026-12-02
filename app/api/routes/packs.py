from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.schemas.pack import PackBlockDetail, PackSummary
from app.schemas.puzzle import CheckResultResponse, CheckSubmit
from app.services import pack_service
from app.services.puzzle_service import check_answers

router = APIRouter()


def _not_found(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=message,
    )


@router.get("", response_model=list[PackSummary])
def list_packs() -> list[dict[str, object]]:
    """Lista los packs de minicrucigramas disponibles."""
    return pack_service.list_packs()


@router.get("/{pack_id}/blocks/{block_id}", response_model=PackBlockDetail)
def get_pack_block(pack_id: str, block_id: str) -> dict[str, object]:
    """Devuelve un bloque con sus minis, sin exponer respuestas."""
    try:
        return pack_service.get_block(pack_id, block_id)
    except pack_service.PackNotFoundError as exc:
        raise _not_found("Bloque de práctica no encontrado.") from exc


@router.post(
    "/{pack_id}/blocks/{block_id}/minis/{mini_id}/check",
    response_model=CheckResultResponse,
)
def check_pack_mini(
    pack_id: str,
    block_id: str,
    mini_id: str,
    payload: CheckSubmit,
) -> CheckResultResponse:
    """Verifica un mini con soluciones internas sin revelarlas."""
    try:
        mini = pack_service.get_mini_raw(pack_id, block_id, mini_id)
    except pack_service.PackNotFoundError as exc:
        raise _not_found("Minicrucigrama no encontrado.") from exc
    return check_answers(mini, payload.answers)
