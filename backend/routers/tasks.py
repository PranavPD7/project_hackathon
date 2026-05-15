"""
/tasks — CRUD + status updates for action items
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models.task import Task
from backend.schemas import TaskCreate, TaskUpdate, TaskResponse

router = APIRouter(prefix="/tasks", tags=["Tasks"])


def _to_response(t: Task) -> TaskResponse:
    return TaskResponse(
        id=str(t.id),
        meeting_id=str(t.meeting_id) if t.meeting_id else None,
        title=t.title,
        owner=t.owner,
        deadline_raw=t.deadline_raw,
        deadline=t.deadline,
        priority=t.priority,
        priority_score=t.priority_score,
        status=t.status,
        dependency=t.dependency,
        escalation_count=t.escalation_count,
        created_at=t.created_at,
    )


@router.get("/", response_model=list[TaskResponse])
def list_tasks(
    status_filter: str | None = None,
    owner: str | None = None,
    priority: str | None = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    q = db.query(Task)
    if status_filter:
        q = q.filter(Task.status == status_filter)
    if owner:
        q = q.filter(Task.owner.ilike(f"%{owner}%"))
    if priority:
        q = q.filter(Task.priority == priority)
    tasks = q.order_by(Task.priority_score.desc()).offset(skip).limit(limit).all()
    return [_to_response(t) for t in tasks]


@router.post("/", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreate, db: Session = Depends(get_db)):
    task = Task(
        title=payload.title,
        owner=payload.owner,
        deadline_raw=payload.deadline_raw,
        deadline=payload.deadline,
        priority=payload.priority,
        dependency=payload.dependency,
        meeting_id=payload.meeting_id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return _to_response(task)


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(task_id: str, db: Session = Depends(get_db)):
    t = db.query(Task).filter(Task.id == task_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    return _to_response(t)


@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(task_id: str, payload: TaskUpdate, db: Session = Depends(get_db)):
    t = db.query(Task).filter(Task.id == task_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(t, field, value)
    db.commit()
    db.refresh(t)
    return _to_response(t)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: str, db: Session = Depends(get_db)):
    t = db.query(Task).filter(Task.id == task_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(t)
    db.commit()
