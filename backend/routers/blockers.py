"""
/blockers — manage impediments + resolve
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime
from backend.database import get_db
from backend.models.blocker import Blocker
from backend.schemas import BlockerCreate, BlockerResponse

router = APIRouter(prefix="/blockers", tags=["Blockers"])


def _to_response(b: Blocker) -> BlockerResponse:
    return BlockerResponse(
        id=str(b.id),
        meeting_id=str(b.meeting_id) if b.meeting_id else None,
        description=b.description,
        severity=b.severity,
        is_recurring=b.is_recurring,
        recurrence_count=b.recurrence_count,
        is_resolved=b.is_resolved,
        created_at=b.created_at,
    )


@router.get("/", response_model=list[BlockerResponse])
def list_blockers(
    unresolved_only: bool = True,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    q = db.query(Blocker)
    if unresolved_only:
        q = q.filter(Blocker.is_resolved == False)
    blockers = q.order_by(Blocker.recurrence_count.desc()).offset(skip).limit(limit).all()
    return [_to_response(b) for b in blockers]


@router.post("/", response_model=BlockerResponse, status_code=status.HTTP_201_CREATED)
def create_blocker(payload: BlockerCreate, db: Session = Depends(get_db)):
    # check for existing similar blocker and increment recurrence
    existing = (
        db.query(Blocker)
        .filter(Blocker.description.ilike(f"%{payload.description[:40]}%"), Blocker.is_resolved == False)
        .first()
    )
    if existing:
        existing.recurrence_count += 1
        db.commit()
        db.refresh(existing)
        return _to_response(existing)

    blocker = Blocker(
        meeting_id=payload.meeting_id,
        description=payload.description,
        severity=payload.severity,
    )
    db.add(blocker)
    db.commit()
    db.refresh(blocker)
    return _to_response(blocker)


@router.patch("/{blocker_id}/resolve", response_model=BlockerResponse)
def resolve_blocker(blocker_id: str, db: Session = Depends(get_db)):
    b = db.query(Blocker).filter(Blocker.id == blocker_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Blocker not found")
    b.is_resolved = True
    b.resolved_at = datetime.utcnow()
    db.commit()
    db.refresh(b)
    return _to_response(b)
