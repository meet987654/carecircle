"""Request and response shapes for the API (Pydantic models).

FastAPI uses them to validate incoming JSON (wrong input -> 422) and to decide
exactly which fields go back to the browser.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models import TaskCategory, TaskStatus


class ORM(BaseModel):
    """Base for response models that can be built straight from a database object."""

    model_config = ConfigDict(from_attributes=True)


class MemberOut(ORM):
    """A family member as the browser sees them (no email, no password hash)."""

    id: int
    name: str
    relation: str | None


class LoginRequest(BaseModel):
    """Body of POST /api/auth/login."""

    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=200)


class LoginOut(BaseModel):
    member: MemberOut
    # Also set as an httpOnly cookie; returned for API clients that prefer a Bearer header.
    token: str


class RecipientOut(ORM):
    """The care recipient plus their family, for GET /api/recipient."""

    id: int
    name: str
    display_name: str
    timezone: str
    members: list[MemberOut]


class TaskOut(ORM):
    """One task as sent to the browser."""

    id: int
    title: str
    category: TaskCategory
    notes: str | None
    due_at: datetime
    status: TaskStatus
    repeats_daily: bool
    completed_at: datetime | None
    completed_by: MemberOut | None

    @classmethod
    def from_task(cls, task) -> TaskOut:
        """Copy the columns, and add repeats_daily (true if it came from a schedule)."""
        return cls.model_validate(
            {
                **{k: getattr(task, k) for k in ("id", "title", "category", "notes", "due_at",
                                                 "status", "completed_at")},
                "repeats_daily": task.schedule_id is not None,
                "completed_by": task.completed_by,
            }
        )


class TaskCreate(BaseModel):
    """Body of POST /api/tasks (the Add-task form)."""

    title: str = Field(min_length=1, max_length=200)
    category: TaskCategory = TaskCategory.other
    notes: str | None = Field(default=None, max_length=2000)
    # A naive datetime ("2026-11-26T20:00") is read in the care recipient's timezone,
    # so a relative abroad adding "8 pm" means 8 pm where Mum is.
    due_at: datetime
    repeats_daily: bool = False


class TaskUpdate(BaseModel):
    """Body of PATCH /api/tasks/{id}. Every field is optional; only sent ones change."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    category: TaskCategory | None = None
    notes: str | None = Field(default=None, max_length=2000)
    due_at: datetime | None = None


class TodayOut(BaseModel):
    """Response of GET /api/today: the three lists the Today screen shows."""

    date: str
    timezone: str
    now: datetime
    overdue: list[TaskOut]
    due: list[TaskOut]
    done: list[TaskOut]


class Turn(BaseModel):
    """An earlier question and answer in the same conversation."""

    question: str = Field(max_length=500)
    answer: str = Field(max_length=2000)


class AskRequest(BaseModel):
    """Body of POST /api/assistant/ask."""

    question: str = Field(min_length=1, max_length=500)
    # Earlier turns, oldest first, so follow-ups like "did she take it?" make sense.
    # The client keeps the conversation; the server stays stateless.
    history: list[Turn] = Field(default_factory=list, max_length=6)
    channel: Literal["text", "voice"] = "text"
    # For voice: how long speech-to-text took (reported by the client, which called it).
    stt_ms: int | None = Field(default=None, ge=0, le=120_000)


class VoiceConfigOut(BaseModel):
    """Tells the browser whether to use the server or its own speech features."""

    stt: Literal["server", "browser"]
    tts: Literal["server", "browser"]


class TranscriptOut(BaseModel):
    """Speech-to-text result: the words heard, and how long it took in ms."""

    text: str
    ms: int


class SpeakRequest(BaseModel):
    """Body of POST /api/voice/speak: one sentence to turn into audio."""

    text: str = Field(min_length=1, max_length=600)


class InteractionOut(ORM):
    """One row of the AI log (GET /api/assistant/interactions)."""

    id: int
    member_id: int | None
    channel: str
    stt_ms: int | None
    question: str
    context: dict
    prompt: str | None
    answer: str
    provider: str
    model: str | None
    status: str
    error: str | None
    first_token_ms: int | None
    latency_ms: int | None
    feedback: int | None
    created_at: datetime


class FeedbackRequest(BaseModel):
    """The thumbs up / down on an answer."""

    helpful: bool
