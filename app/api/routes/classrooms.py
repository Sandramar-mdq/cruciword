from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import case, delete, distinct, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_active_user,
    get_current_teacher_user,
    require_student,
    role_value,
)
from app.db.database import get_db
from app.schemas.classroom import (
    ClassroomCreate,
    ClassroomDetailResponse,
    ClassroomJoin,
    ClassroomProgressResponse,
    ClassroomResponse,
    ClassroomStudentResponse,
    ClassroomUpdate,
)
from app.schemas.word_list import AssignedWordListResponse, WordListAssignmentCreate
from app.services.classroom_service import (
    MAX_ACTIVE_CLASSROOMS_PER_TEACHER,
    MAX_CODE_ATTEMPTS,
    MAX_STUDENTS_PER_CLASSROOM,
    generate_join_code,
    normalize_join_code,
)
from models import (
    Classroom,
    ClassroomStatus,
    Puzzle,
    User,
    UserProgress,
    WordList,
    classroom_word_lists,
    student_classrooms,
)

router = APIRouter()


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Aula no encontrada.",
    )


def _code_conflict() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="No se pudo generar un código de aula único.",
    )


def _is_admin(user: User) -> bool:
    """Compatibilidad interna: la administración no gestiona aulas docentes."""
    return False


def _student_count(db: Session, classroom_id: int) -> int:
    """Devuelve el número de estudiantes matriculados en un aula."""
    count = db.scalar(
        select(func.count())
        .select_from(student_classrooms)
        .where(student_classrooms.c.classroom_id == classroom_id)
    )
    return int(count or 0)


def _student_counts(db: Session, classroom_ids: list[int]) -> dict[int, int]:
    """Devuelve los conteos de estudiantes de varias aulas en una consulta."""
    if not classroom_ids:
        return {}
    rows = db.execute(
        select(
            student_classrooms.c.classroom_id,
            func.count(student_classrooms.c.student_id),
        )
        .where(student_classrooms.c.classroom_id.in_(classroom_ids))
        .group_by(student_classrooms.c.classroom_id)
    ).all()
    return {int(row[0]): int(row[1]) for row in rows}


def _active_teacher_classroom_count(db: Session, teacher_id: int) -> int:
    """Cuenta solo aulas activas del docente; archivar libera un lugar."""
    count = db.scalar(
        select(func.count())
        .select_from(Classroom)
        .where(
            Classroom.teacher_id == teacher_id,
            Classroom.status == ClassroomStatus.ACTIVE,
        )
    )
    return int(count or 0)


def _to_response(classroom: Classroom, student_count: int) -> ClassroomResponse:
    """Mapea el modelo al contrato público usando join_code."""
    return ClassroomResponse(
        id=classroom.id,
        name=classroom.name,
        description=classroom.description,
        join_code=classroom.invite_code,
        teacher_id=classroom.teacher_id,
        status=getattr(classroom.status, "value", classroom.status),
        student_count=student_count,
        created_at=classroom.created_at,
        updated_at=classroom.updated_at,
    )


def _assigned_lists(db: Session, classroom_id: int) -> list[AssignedWordListResponse]:
    """Devuelve las listas asignadas a un aula con fecha y tamaño."""
    rows = db.execute(
        select(WordList, classroom_word_lists.c.assigned_at)
        .join(
            classroom_word_lists,
            classroom_word_lists.c.word_list_id == WordList.id,
        )
        .where(classroom_word_lists.c.classroom_id == classroom_id)
        .order_by(classroom_word_lists.c.assigned_at, WordList.id)
    ).all()
    return [
        AssignedWordListResponse(
            id=word_list.id,
            name=word_list.name,
            description=word_list.description,
            classroom_id=word_list.classroom_id,
            teacher_id=word_list.teacher_id,
            created_at=word_list.created_at,
            word_count=len(word_list.words),
            assigned_at=assigned_at,
        )
        for word_list, assigned_at in rows
    ]


def _progress_response(db: Session, classroom_id: int) -> ClassroomProgressResponse:
    """Construye agregados suaves de progreso sin exponer datos individuales."""
    students_enrolled = _student_count(db, classroom_id)
    puzzles_available = int(
        db.scalar(
            select(func.count())
            .select_from(Puzzle)
            .where(Puzzle.classroom_id == classroom_id)
        )
        or 0
    )
    word_lists_assigned = int(
        db.scalar(
            select(func.count())
            .select_from(classroom_word_lists)
            .where(classroom_word_lists.c.classroom_id == classroom_id)
        )
        or 0
    )
    stats = db.execute(
        select(
            func.count(UserProgress.id),
            func.count(distinct(UserProgress.user_id)),
            func.sum(case((UserProgress.is_completed.is_(True), 1), else_=0)),
            func.avg(UserProgress.score),
            func.sum(case((UserProgress.retention_completed_at.isnot(None), 1), else_=0)),
            func.avg(UserProgress.retention_score),
            func.max(UserProgress.updated_at),
        )
        .select_from(UserProgress)
        .join(Puzzle, Puzzle.id == UserProgress.puzzle_id)
        .join(
            student_classrooms,
            student_classrooms.c.student_id == UserProgress.user_id,
        )
        .where(
            Puzzle.classroom_id == classroom_id,
            student_classrooms.c.classroom_id == classroom_id,
        )
    ).one()

    completed = int(stats[2] or 0)
    denominator = students_enrolled * puzzles_available
    completion_percent = (
        min(100.0, round(100.0 * completed / denominator, 1)) if denominator else 0.0
    )
    return ClassroomProgressResponse(
        classroom_id=classroom_id,
        students_enrolled=students_enrolled,
        students_with_progress=int(stats[1] or 0),
        puzzles_available=puzzles_available,
        puzzles_completed=completed,
        completion_percent=completion_percent,
        average_best_score=round(float(stats[3] or 0), 1),
        retention_completed=int(stats[4] or 0),
        average_retention_score=round(float(stats[5] or 0), 1),
        word_lists_assigned=word_lists_assigned,
        last_activity_at=stats[6],
        generated_at=datetime.now(timezone.utc),
    )


def _assignable_lists(
    db: Session,
    word_list_ids: list[int],
    user: User,
) -> list[WordList]:
    """Resuelve listas existentes que el docente dueño puede asignar."""
    query = select(WordList).where(
        WordList.id.in_(word_list_ids),
        WordList.teacher_id == user.id,
    )
    found = {word_list.id: word_list for word_list in db.scalars(query).all()}
    missing = [word_list_id for word_list_id in word_list_ids if word_list_id not in found]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Listas no encontradas: {missing}.",
        )
    return [found[word_list_id] for word_list_id in word_list_ids]


def _create_classroom_record(
    db: Session,
    name: str,
    description: str | None,
    teacher_id: int,
) -> Classroom:
    """Inserta un aula reintentando si el código generado colisiona."""
    for _ in range(MAX_CODE_ATTEMPTS):
        code = generate_join_code()
        if db.scalar(select(Classroom.id).where(Classroom.invite_code == code)):
            continue
        classroom = Classroom(
            name=name,
            description=description,
            invite_code=code,
            teacher_id=teacher_id,
        )
        db.add(classroom)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            continue
        db.refresh(classroom)
        return classroom
    raise _code_conflict()


def _apply_update(classroom: Classroom, payload: ClassroomUpdate) -> None:
    """Aplica solo los campos enviados explícitamente en el PATCH."""
    fields = payload.model_fields_set
    if "name" in fields and payload.name is not None:
        classroom.name = payload.name
    if "description" in fields:
        classroom.description = payload.description
    if "status" in fields and payload.status is not None:
        classroom.status = ClassroomStatus(payload.status)


def _get_writable_classroom(
    db: Session,
    classroom_id: int,
    user: User,
) -> Classroom:
    """Devuelve un aula editable por su docente dueño."""
    classroom = db.scalar(
        select(Classroom).where(
            Classroom.id == classroom_id,
            Classroom.teacher_id == user.id,
        )
    )
    if classroom is None:
        raise _not_found()
    return classroom


def _get_readable_classroom(
    db: Session,
    classroom_id: int,
    user: User,
) -> Classroom:
    """Devuelve un aula visible por docente dueño o alumno matriculado."""
    classroom = db.scalar(
        select(Classroom)
        .outerjoin(
            student_classrooms,
            student_classrooms.c.classroom_id == Classroom.id,
        )
        .where(
            Classroom.id == classroom_id,
            or_(
                Classroom.teacher_id == user.id,
                student_classrooms.c.student_id == user.id,
            ),
        )
        .distinct()
    )
    if classroom is None:
        raise _not_found()
    return classroom


def _teaching_classrooms(
    db: Session,
    user: User,
    include_archived: bool,
) -> list[Classroom]:
    """Lista las aulas impartidas por el docente autenticado."""
    query = select(Classroom).where(Classroom.teacher_id == user.id)
    if not include_archived:
        query = query.where(Classroom.status == ClassroomStatus.ACTIVE)
    return db.scalars(query.order_by(Classroom.id)).all()


def _enrolled_classrooms(
    db: Session,
    user_id: int,
    include_archived: bool,
) -> list[Classroom]:
    """Lista las aulas a las que está vinculado un usuario."""
    query = (
        select(Classroom)
        .join(
            student_classrooms,
            student_classrooms.c.classroom_id == Classroom.id,
        )
        .where(student_classrooms.c.student_id == user_id)
    )
    if not include_archived:
        query = query.where(Classroom.status == ClassroomStatus.ACTIVE)
    return db.scalars(query.order_by(Classroom.id)).all()


@router.post(
    "",
    response_model=ClassroomResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_classroom(
    payload: ClassroomCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_teacher_user)],
) -> ClassroomResponse:
    """Crea un aula docente con un código de unión único."""
    if _active_teacher_classroom_count(db, current_user.id) >= MAX_ACTIVE_CLASSROOMS_PER_TEACHER:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Ya tienes {MAX_ACTIVE_CLASSROOMS_PER_TEACHER} aulas activas. "
                "Puedes archivar una para abrir otra cuando quieras, sin apuro."
            ),
        )
    classroom = _create_classroom_record(
        db,
        payload.name,
        payload.description,
        current_user.id,
    )
    return _to_response(classroom, 0)


@router.get("", response_model=list[ClassroomResponse])
def list_classrooms(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    include_archived: bool = False,
) -> list[ClassroomResponse]:
    """Lista las aulas impartidas por el docente o las matriculadas por el estudiante."""
    role = role_value(current_user)
    if role == "teacher":
        classrooms = _teaching_classrooms(db, current_user, include_archived)
    elif role == "student":
        classrooms = _enrolled_classrooms(db, current_user.id, include_archived)
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="La administración no gestiona aulas desde esta sección.",
        )
    counts = _student_counts(db, [classroom.id for classroom in classrooms])
    return [_to_response(item, counts.get(item.id, 0)) for item in classrooms]


@router.post("/join", response_model=ClassroomResponse)
def join_classroom(
    payload: ClassroomJoin,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> ClassroomResponse:
    """Une al usuario a un aula activa; repetir la llamada no crea duplicados."""
    classroom = db.scalar(
        select(Classroom).where(Classroom.invite_code == normalize_join_code(payload.join_code))
    )
    if classroom is None or classroom.status != ClassroomStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Código de aula no encontrado.",
        )

    membership = db.scalar(
        select(student_classrooms.c.student_id).where(
            student_classrooms.c.student_id == current_user.id,
            student_classrooms.c.classroom_id == classroom.id,
        )
    )
    if membership is None:
        if _student_count(db, classroom.id) >= MAX_STUDENTS_PER_CLASSROOM:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Este aula ya reúne a {MAX_STUDENTS_PER_CLASSROOM} estudiantes. "
                    "Pídele a tu docente que abra otra aula cuando necesites sumarte."
                ),
            )
        try:
            db.execute(
                student_classrooms.insert().values(
                    student_id=current_user.id,
                    classroom_id=classroom.id,
                )
            )
            db.commit()
        except IntegrityError:
            db.rollback()

    return _to_response(classroom, _student_count(db, classroom.id))


@router.get("/enrolled", response_model=list[ClassroomResponse])
def list_enrolled_classrooms(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    include_archived: bool = False,
) -> list[ClassroomResponse]:
    """Lista las aulas en las que el usuario autenticado está matriculado."""
    classrooms = _enrolled_classrooms(db, current_user.id, include_archived)
    counts = _student_counts(db, [classroom.id for classroom in classrooms])
    return [_to_response(item, counts.get(item.id, 0)) for item in classrooms]


@router.get("/{classroom_id}", response_model=ClassroomDetailResponse)
def get_classroom(
    classroom_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> ClassroomDetailResponse:
    """Devuelve el detalle del aula y sus matriculados básicos."""
    classroom = _get_readable_classroom(db, classroom_id, current_user)
    rows = db.execute(
        select(User.id, User.email, student_classrooms.c.joined_at)
        .join(
            student_classrooms,
            student_classrooms.c.student_id == User.id,
        )
        .where(student_classrooms.c.classroom_id == classroom_id)
        .order_by(student_classrooms.c.joined_at, User.id)
    ).all()
    students = [
        ClassroomStudentResponse(
            id=int(row[0]),
            username=str(row[1]),
            joined_at=row[2],
        )
        for row in rows
    ]
    response = _to_response(classroom, len(students))
    return ClassroomDetailResponse(**response.model_dump(), students=students)


@router.patch("/{classroom_id}", response_model=ClassroomResponse)
def update_classroom(
    classroom_id: int,
    payload: ClassroomUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_teacher_user)],
) -> ClassroomResponse:
    """Actualiza nombre, descripción, estado o código de invitación."""
    _get_writable_classroom(db, classroom_id, current_user)
    attempts = MAX_CODE_ATTEMPTS if payload.regenerate_code else 1

    for _ in range(attempts):
        classroom = db.get(Classroom, classroom_id)
        if classroom is None:
            raise _not_found()
        _apply_update(classroom, payload)
        if payload.regenerate_code:
            code = generate_join_code()
            exists = db.scalar(
                select(Classroom.id).where(
                    Classroom.invite_code == code,
                    Classroom.id != classroom_id,
                )
            )
            if exists is not None:
                db.rollback()
                continue
            classroom.invite_code = code
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            continue
        db.refresh(classroom)
        return _to_response(classroom, _student_count(db, classroom_id))

    raise _code_conflict()


@router.post(
    "/{classroom_id}/lists",
    response_model=list[AssignedWordListResponse],
    status_code=status.HTTP_201_CREATED,
)
def assign_word_lists(
    classroom_id: int,
    payload: WordListAssignmentCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_teacher_user)],
) -> list[AssignedWordListResponse]:
    """Asigna una o varias listas existentes al aula indicada."""
    classroom = _get_writable_classroom(db, classroom_id, current_user)
    word_lists = _assignable_lists(db, payload.word_list_ids, current_user)
    already_assigned = set(
        db.scalars(
            select(classroom_word_lists.c.word_list_id).where(
                classroom_word_lists.c.classroom_id == classroom.id
            )
        ).all()
    )
    for word_list in word_lists:
        if word_list.id not in already_assigned:
            db.execute(
                classroom_word_lists.insert().values(
                    classroom_id=classroom.id,
                    word_list_id=word_list.id,
                )
            )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
    return _assigned_lists(db, classroom.id)


@router.get("/{classroom_id}/lists", response_model=list[AssignedWordListResponse])
def list_assigned_word_lists(
    classroom_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> list[AssignedWordListResponse]:
    """Lista las asignaciones visibles para docente dueño o alumno matriculado."""
    classroom = _get_readable_classroom(db, classroom_id, current_user)
    return _assigned_lists(db, classroom.id)


@router.get("/{classroom_id}/progress", response_model=ClassroomProgressResponse)
def get_classroom_progress(
    classroom_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_teacher_user)],
) -> ClassroomProgressResponse:
    """Muestra avance agregado del aula al docente propietario."""
    classroom = _get_writable_classroom(db, classroom_id, current_user)
    return _progress_response(db, classroom.id)


@router.delete(
    "/{classroom_id}/lists/{list_id}",
    response_class=Response,
    status_code=status.HTTP_204_NO_CONTENT,
)
def unassign_word_list(
    classroom_id: int,
    list_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_teacher_user)],
) -> Response:
    """Desasigna una lista del aula sin borrar la lista original."""
    classroom = _get_writable_classroom(db, classroom_id, current_user)
    if db.get(WordList, list_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lista no encontrada.",
        )
    db.execute(
        delete(classroom_word_lists).where(
            classroom_word_lists.c.classroom_id == classroom.id,
            classroom_word_lists.c.word_list_id == list_id,
        )
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{classroom_id}/membership", response_class=Response, status_code=status.HTTP_204_NO_CONTENT)
def leave_classroom(
    classroom_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_student)],
) -> Response:
    """Permite que un estudiante salga de un aula cuando lo desee."""
    classroom = db.get(Classroom, classroom_id)
    if classroom is None:
        raise _not_found()
    membership = db.scalar(
        select(student_classrooms.c.student_id).where(
            student_classrooms.c.student_id == current_user.id,
            student_classrooms.c.classroom_id == classroom_id,
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No estabas inscrito en este aula.",
        )
    db.execute(
        delete(student_classrooms).where(
            student_classrooms.c.student_id == current_user.id,
            student_classrooms.c.classroom_id == classroom_id,
        )
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/{classroom_id}/students/{student_id}",
    response_class=Response,
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_student_from_classroom(
    classroom_id: int,
    student_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_teacher_user)],
) -> Response:
    """Permite al docente quitar a un alumno del aula con un gesto claro."""
    classroom = _get_writable_classroom(db, classroom_id, current_user)
    membership = db.scalar(
        select(student_classrooms.c.student_id).where(
            student_classrooms.c.student_id == student_id,
            student_classrooms.c.classroom_id == classroom.id,
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ese alumno no estáinscrito en este aula.",
        )
    db.execute(
        delete(student_classrooms).where(
            student_classrooms.c.student_id == student_id,
            student_classrooms.c.classroom_id == classroom.id,
        )
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
