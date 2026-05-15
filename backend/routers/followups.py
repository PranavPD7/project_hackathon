"""
/followups — list and mark follow-ups as sent
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime
from backend.database import get_db
from backend.models.followup import FollowUp
from backend.schemas import FollowUpResponse

router = APIRouter(prefix="/followups", tags=["Follow-Ups"])


def _to_response(f: FollowUp) -> FollowUpResponse:
    return FollowUpResponse(
        id=str(f.id),
        meeting_id=str(f.meeting_id) if f.meeting_id else None,
        follow_up_type=f.follow_up_type,
        description=f.description,
        assignee=f.assignee,
        due_date=f.due_date,
        is_sent=f.is_sent,
        created_at=f.created_at,
    )


@router.get("/", response_model=list[FollowUpResponse])
def list_followups(
    unsent_only: bool = False,
    follow_up_type: str | None = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    q = db.query(FollowUp)
    if unsent_only:
        q = q.filter(FollowUp.is_sent == False)
    if follow_up_type:
        q = q.filter(FollowUp.follow_up_type == follow_up_type)
    followups = q.order_by(FollowUp.created_at.desc()).offset(skip).limit(limit).all()
    return [_to_response(f) for f in followups]


@router.patch("/{followup_id}/mark-sent", response_model=FollowUpResponse)
def mark_sent(followup_id: str, db: Session = Depends(get_db)):
    f = db.query(FollowUp).filter(FollowUp.id == followup_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="Follow-up not found")
    f.is_sent = True
    f.sent_at = datetime.utcnow()
    db.commit()
    db.refresh(f)
    return _to_response(f)
