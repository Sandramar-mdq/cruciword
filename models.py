from __future__ import annotations

from datetime import datetime
from enum import Enum

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class UserRole(str, Enum):
    STUDENT = "student"
    TEACHER = "teacher"
    ADMIN = "admin"


class AccountType(str, Enum):
    FREE = "free"
    PREMIUM = "premium"
    INSTITUTIONAL = "institutional"


class ClassroomStatus(str, Enum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class Level(str, Enum):
    A1 = "A1"
    A2 = "A2"
    B1 = "B1"
    B2 = "B2"
    C1 = "C1"


class PuzzleDirection(str, Enum):
    ACROSS = "across"
    DOWN = "down"


def _enum_values(enum_cls: type[Enum]) -> list[str]:
    return [str(member.value) for member in enum_cls]


student_classrooms = Table(
    "student_classrooms",
    Base.metadata,
    Column(
        "student_id",
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "classroom_id",
        Integer,
        ForeignKey("classrooms.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "joined_at",
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    ),
)

word_list_words = Table(
    "word_list_words",
    Base.metadata,
    Column(
        "word_list_id",
        Integer,
        ForeignKey("word_lists.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "word_id",
        Integer,
        ForeignKey("words.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

classroom_word_lists = Table(
    "classroom_word_lists",
    Base.metadata,
    Column(
        "classroom_id",
        Integer,
        ForeignKey("classrooms.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "word_list_id",
        Integer,
        ForeignKey("word_lists.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
    Column(
        "assigned_at",
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    ),
)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        SAEnum(UserRole, name="user_role", values_callable=_enum_values),
        default=UserRole.STUDENT,
        server_default="student",
        nullable=False,
    )
    account_type: Mapped[AccountType] = mapped_column(
        SAEnum(AccountType, name="account_type", values_callable=_enum_values),
        default=AccountType.FREE,
        server_default="free",
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    classrooms_taught: Mapped[list[Classroom]] = relationship(
        back_populates="teacher",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    classrooms_enrolled: Mapped[list[Classroom]] = relationship(
        secondary=student_classrooms,
        back_populates="students",
        passive_deletes=True,
    )
    word_lists: Mapped[list[WordList]] = relationship(
        back_populates="teacher",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    progress: Mapped[list[UserProgress]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    practice_states: Mapped[list[UserPracticeState]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Classroom(Base):
    __tablename__ = "classrooms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    teacher_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    invite_code: Mapped[str] = mapped_column(
        String(24),
        unique=True,
        index=True,
        nullable=False,
    )
    status: Mapped[ClassroomStatus] = mapped_column(
        SAEnum(ClassroomStatus, name="classroom_status", values_callable=_enum_values),
        default=ClassroomStatus.ACTIVE,
        server_default="active",
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    teacher: Mapped[User] = relationship(back_populates="classrooms_taught")
    students: Mapped[list[User]] = relationship(
        secondary=student_classrooms,
        back_populates="classrooms_enrolled",
        passive_deletes=True,
    )
    puzzles: Mapped[list[Puzzle]] = relationship(
        back_populates="classroom",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    word_lists: Mapped[list[WordList]] = relationship(
        back_populates="classroom",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    assigned_word_lists: Mapped[list[WordList]] = relationship(
        secondary=classroom_word_lists,
        back_populates="assigned_classrooms",
        passive_deletes=True,
    )


class Word(Base):
    __tablename__ = "words"
    __table_args__ = (
        UniqueConstraint("word", "level", name="uq_word_word_level"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    word: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    translation: Mapped[str] = mapped_column(String(160), nullable=False)
    level: Mapped[Level] = mapped_column(
        SAEnum(Level, name="level", values_callable=_enum_values),
        default=Level.A1,
        server_default="A1",
        index=True,
        nullable=False,
    )
    theme: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    definition_en: Mapped[str] = mapped_column(Text, nullable=False)
    synonym_hint: Mapped[str | None] = mapped_column(String(120), nullable=True)
    example: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_power: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=false(),
        nullable=False,
    )
    sponsored_by: Mapped[str | None] = mapped_column(String(100), nullable=True)

    word_lists: Mapped[list[WordList]] = relationship(
        secondary=word_list_words,
        back_populates="words",
    )


class WordList(Base):
    __tablename__ = "word_lists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    teacher_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    classroom_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("classrooms.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    teacher: Mapped[User] = relationship(back_populates="word_lists")
    classroom: Mapped[Classroom | None] = relationship(back_populates="word_lists")
    words: Mapped[list[Word]] = relationship(
        secondary=word_list_words,
        back_populates="word_lists",
    )
    assigned_classrooms: Mapped[list[Classroom]] = relationship(
        secondary=classroom_word_lists,
        back_populates="assigned_word_lists",
        passive_deletes=True,
    )


class Puzzle(Base):
    __tablename__ = "puzzles"
    __table_args__ = (
        UniqueConstraint("title", "level", name="uq_puzzle_title_level"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    theme: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    level: Mapped[Level] = mapped_column(
        SAEnum(Level, name="level", values_callable=_enum_values),
        default=Level.A1,
        server_default="A1",
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    rows: Mapped[int] = mapped_column(Integer, nullable=False)
    cols: Mapped[int] = mapped_column(Integer, nullable=False)
    classroom_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("classrooms.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )

    classroom: Mapped[Classroom | None] = relationship(back_populates="puzzles")
    puzzle_words: Mapped[list[PuzzleWord]] = relationship(
        back_populates="puzzle",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="PuzzleWord.number",
    )
    progress: Mapped[list[UserProgress]] = relationship(
        back_populates="puzzle",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class PuzzleWord(Base):
    __tablename__ = "puzzle_words"
    __table_args__ = (
        UniqueConstraint(
            "puzzle_id",
            "number",
            "direction",
            name="uq_puzzle_word_number_direction",
        ),
        CheckConstraint("number >= 1", name="ck_puzzle_word_number_positive"),
        CheckConstraint("row >= 0", name="ck_puzzle_word_row_non_negative"),
        CheckConstraint("col >= 0", name="ck_puzzle_word_col_non_negative"),
        CheckConstraint("answer <> ''", name="ck_puzzle_word_answer_not_empty"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    puzzle_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("puzzles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    word_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("words.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    answer: Mapped[str] = mapped_column(String(80), nullable=False)
    clue_text: Mapped[str] = mapped_column(Text, nullable=False)
    static_hint: Mapped[str | None] = mapped_column(String(120), nullable=True)
    audio_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    direction: Mapped[PuzzleDirection] = mapped_column(
        SAEnum(
            PuzzleDirection,
            name="puzzle_direction",
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    row: Mapped[int] = mapped_column(Integer, nullable=False)
    col: Mapped[int] = mapped_column(Integer, nullable=False)

    puzzle: Mapped[Puzzle] = relationship(back_populates="puzzle_words")
    word: Mapped[Word | None] = relationship()


class UserProgress(Base):
    __tablename__ = "user_progress"
    __table_args__ = (
        UniqueConstraint("user_id", "puzzle_id", name="uq_user_progress_user_puzzle"),
        CheckConstraint("score >= 0", name="ck_user_progress_score_non_negative"),
        CheckConstraint("hints_used >= 0", name="ck_user_progress_hints_used_non_negative"),
        CheckConstraint(
            "retention_score IS NULL OR retention_score >= 0",
            name="ck_user_progress_retention_score_non_negative",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    puzzle_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("puzzles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    is_completed: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=false(),
        nullable=False,
    )
    score: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    hints_used: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    power_badge_earned: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=false(),
        nullable=False,
    )
    retention_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    retention_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user: Mapped[User] = relationship(back_populates="progress")
    puzzle: Mapped[Puzzle] = relationship(back_populates="progress")


class UserPracticeState(Base):
    __tablename__ = "user_practice_states"
    __table_args__ = (
        CheckConstraint(
            "source IN ('puzzles', 'packs')",
            name="ck_user_practice_state_source",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    item_key: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    level: Mapped[str | None] = mapped_column(String(8), nullable=True)
    puzzle_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("puzzles.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    pack_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    block_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mini_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    snapshot: Mapped[dict[str, object]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user: Mapped[User] = relationship(back_populates="practice_states")
    puzzle: Mapped[Puzzle | None] = relationship()


class PackFeedback(Base):
    __tablename__ = "pack_feedback"
    __table_args__ = (
        UniqueConstraint("client_event_id", name="uq_pack_feedback_client_event_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    client_event_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    needs_more_content: Mapped[bool] = mapped_column(Boolean, nullable=False)
    suggestion_text: Mapped[str | None] = mapped_column(String(280), nullable=True)
    cefr_level: Mapped[str | None] = mapped_column(String(8), nullable=True)
    pack_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

class AnonTelemetryEvent(Base):
    __tablename__ = "anon_telemetry_events"
    __table_args__ = (
        UniqueConstraint("event_id", name="uq_anon_telemetry_event_id"),
        CheckConstraint(
            "event_type IN ('app_open', 'game_start', 'game_complete', 'game_abandon')",
            name="ck_anon_telemetry_event_type",
        ),
        CheckConstraint("duration_seconds IS NULL OR duration_seconds >= 0", name="ck_anon_telemetry_duration_non_negative"),
        CheckConstraint("words_solved IS NULL OR words_solved >= 0", name="ck_anon_telemetry_words_solved_non_negative"),
        CheckConstraint("words_total IS NULL OR words_total >= 0", name="ck_anon_telemetry_words_total_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    anon_session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    cefr_level: Mapped[str | None] = mapped_column(String(8), nullable=True)
    pack_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    words_solved: Mapped[int | None] = mapped_column(Integer, nullable=True)
    words_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    client_created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AuthTelemetryEvent(Base):
    __tablename__ = "auth_telemetry_events"
    __table_args__ = (
        UniqueConstraint("event_id", name="uq_auth_telemetry_event_id"),
        CheckConstraint(
            "event_type IN ('app_open', 'game_start', 'game_complete', 'game_abandon')",
            name="ck_auth_telemetry_event_type",
        ),
        CheckConstraint("duration_seconds IS NULL OR duration_seconds >= 0", name="ck_auth_telemetry_duration_non_negative"),
        CheckConstraint("words_solved IS NULL OR words_solved >= 0", name="ck_auth_telemetry_words_solved_non_negative"),
        CheckConstraint("words_total IS NULL OR words_total >= 0", name="ck_auth_telemetry_words_total_non_negative"),
        CheckConstraint("enrolled_classrooms_count >= 0", name="ck_auth_telemetry_enrolled_count_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_role: Mapped[str] = mapped_column(String(32), nullable=False)
    user_context: Mapped[str] = mapped_column(String(32), nullable=False)
    classroom_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("classrooms.id", ondelete="SET NULL"), index=True, nullable=True
    )
    enrolled_classrooms_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    cefr_level: Mapped[str | None] = mapped_column(String(8), nullable=True)
    pack_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    words_solved: Mapped[int | None] = mapped_column(Integer, nullable=True)
    words_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    client_created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped[User] = relationship()


class TeacherEnablementCode(Base):
    __tablename__ = "teacher_enablement_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    created_by_admin_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    redeemed_by_user_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    redeemed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_by_admin: Mapped[User] = relationship(foreign_keys=[created_by_admin_id])
    redeemed_by_user: Mapped[User | None] = relationship(foreign_keys=[redeemed_by_user_id])
