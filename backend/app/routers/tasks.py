"""Task endpoints: Today screen, list/create/edit/delete, mark done and reopen.

Routers stay thin: they check the request belongs to the logged-in family and
turn results into JSON. The real rules live in app/services/tasks.py.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.auth import current_member
from app.deps import current_recipient, utcnow
from app.models import CareRecipient, CareTask, FamilyMember, TaskSchedule, TaskStatus
from app.schemas import RecipientOut, TaskCreate, TaskOut, TaskUpdate, TodayOut
from app.services import tasks as svc

router = APIRouter(prefix="/api")


def _localize(dt: datetime, recipient: CareRecipient) -> datetime:
    """Naive datetimes from the client are wall-clock time where the care recipient lives."""
    return dt.replace(tzinfo=ZoneInfo(recipient.timezone)) if dt.tzinfo is None else dt


def _get_task(db: Session, recipient: CareRecipient, task_id: int) -> CareTask:
    """Load a task of THIS family. Another family's task gives 404, same as missing."""
    task = db.get(CareTask, task_id)
    if task is None or task.recipient_id != recipient.id:
        raise HTTPException(404, "Task not found")
    return task


@router.get("/recipient", response_model=RecipientOut)
def get_recipient(recipient: CareRecipient = Depends(current_recipient)):
    """The care recipient and family members (header name, timezone)."""
    return recipient


@router.get("/today", response_model=TodayOut)
def today(db: Session = Depends(get_db), recipient: CareRecipient = Depends(current_recipient)):
    """The Today screen: overdue / still to do / done, for the recipient's local day."""
    now = utcnow()
    groups = svc.get_today(db, recipient, now)
    return TodayOut(
        # "Today" is the date where Mum lives, not the server's or the viewer's date.
        date=now.astimezone(ZoneInfo(recipient.timezone)).date().isoformat(),
        timezone=recipient.timezone,
        now=now,
        overdue=[TaskOut.from_task(t) for t in groups.overdue],
        due=[TaskOut.from_task(t) for t in groups.due],
        done=[TaskOut.from_task(t) for t in groups.done],
    )


@router.get("/tasks", response_model=list[TaskOut])
def list_tasks(
    on: date | None = None,
    status: TaskStatus | None = None,
    db: Session = Depends(get_db),
    recipient: CareRecipient = Depends(current_recipient),
):
    """All tasks, optionally only one local day (?on=YYYY-MM-DD) and/or one status."""
    return [TaskOut.from_task(t) for t in svc.list_tasks(db, recipient, on, status)]


@router.post("/tasks", response_model=TaskOut, status_code=201)
def create_task(
    body: TaskCreate,
    db: Session = Depends(get_db),
    recipient: CareRecipient = Depends(current_recipient),
    member: FamilyMember = Depends(current_member),
):
    """Add a task. With repeats_daily, also create a schedule so it comes back every day."""
    due_at = _localize(body.due_at, recipient)

    schedule_id = None
    if body.repeats_daily:
        schedule = TaskSchedule(
            recipient_id=recipient.id,
            title=body.title,
            category=body.category,
            notes=body.notes,
            # Keep only the local clock time (e.g. 20:00); each day's instant is built from it.
            time_of_day=due_at.astimezone(ZoneInfo(recipient.timezone)).time(),
        )
        db.add(schedule)
        db.flush()  # get the schedule's id before the task row points at it
        schedule_id = schedule.id

    task = CareTask(
        recipient_id=recipient.id,
        schedule_id=schedule_id,
        title=body.title,
        category=body.category,
        notes=body.notes,
        due_at=due_at,
        status=TaskStatus.pending,
        created_by_id=member.id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return TaskOut.from_task(task)


@router.patch("/tasks/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int,
    body: TaskUpdate,
    db: Session = Depends(get_db),
    recipient: CareRecipient = Depends(current_recipient),
):
    """Edit a task. Only the fields sent in the body change.

    Note: this edits only this one row, not its schedule. (Not used by the UI.)
    """
    task = _get_task(db, recipient, task_id)
    changes = body.model_dump(exclude_unset=True)  # only the fields the client sent
    if "due_at" in changes and changes["due_at"] is not None:
        changes["due_at"] = _localize(changes["due_at"], recipient)
    for field, value in changes.items():
        setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return TaskOut.from_task(task)


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    recipient: CareRecipient = Depends(current_recipient),
):
    """Deleting a repeating task also stops the daily repeat (otherwise it would reappear)."""
    task = _get_task(db, recipient, task_id)
    if task.schedule_id is not None:
        schedule = db.get(TaskSchedule, task.schedule_id)
        if schedule is not None:
            schedule.active = False
    db.delete(task)
    db.commit()
    return Response(status_code=204)


@router.post(
    "/tasks/{task_id}/complete",
    response_model=TaskOut,
    responses={409: {"description": "Someone else already marked it done"}},
)
def complete_task(
    task_id: int,
    db: Session = Depends(get_db),
    recipient: CareRecipient = Depends(current_recipient),
    member: FamilyMember = Depends(current_member),
):
    """Recorded as done by whoever is logged in, never by an id the client sends."""
    _get_task(db, recipient, task_id)  # 404 unless the task is this family's
    try:
        task = svc.complete_task(db, task_id, member.id, utcnow())
    except svc.TaskAlreadyDone as exc:
        # Lost the race: someone else's tap got there first. Tell the user who.
        done = exc.task
        who = done.completed_by.name if done.completed_by else "Someone"
        return JSONResponse(
            status_code=409,
            content={
                "detail": f"{who} already marked this done",
                "task": TaskOut.from_task(done).model_dump(mode="json"),
            },
        )
    return TaskOut.from_task(task)


@router.post("/tasks/{task_id}/reopen", response_model=TaskOut)
def reopen_task(
    task_id: int,
    db: Session = Depends(get_db),
    recipient: CareRecipient = Depends(current_recipient),
):
    """Undo a mistaken "done" tap."""
    task = svc.reopen_task(db, _get_task(db, recipient, task_id))
    return TaskOut.from_task(task)
