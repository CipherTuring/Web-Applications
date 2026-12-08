"""Alertas, intervenciones, tarjetas de psicoeducación y recursos de crisis."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.content.cards import CARDS
from app.content.crisis import CRISIS_RESOURCES
from app.dashboard import alert_out
from app.db import get_db
from app.deps import current_user
from app.models import Alert, Intervention, User
from app.schemas import AlertOut, InterventionOut

router = APIRouter(prefix="/api", tags=["apoyo"])


@router.get("/alerts", response_model=list[AlertOut])
def list_alerts(
    include_resolved: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    q = select(Alert).where(Alert.user_id == user.id).order_by(Alert.ts.desc())
    if not include_resolved:
        q = q.where(Alert.status != "resolved")
    return [alert_out(a) for a in db.scalars(q.limit(100))]


@router.post("/alerts/{alert_id}/seen", response_model=AlertOut)
def mark_seen(
    alert_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    a = db.get(Alert, alert_id)
    if a is None or a.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alerta no encontrada")
    if a.status == "active":
        a.status = "seen"
        db.commit()
    return alert_out(a)


def _intervention_out(i: Intervention) -> InterventionOut:
    return InterventionOut(
        id=i.id,
        alert_id=i.alert_id,
        type=i.type,
        title=CARDS.get(i.type, {}).get("title", i.type),
        shown_at=i.shown_at,
        completed=i.completed,
    )


@router.get("/interventions", response_model=list[InterventionOut])
def list_interventions(
    db: Session = Depends(get_db), user: User = Depends(current_user)
):
    rows = db.scalars(
        select(Intervention)
        .where(Intervention.user_id == user.id)
        .order_by(Intervention.shown_at.desc())
        .limit(50)
    )
    return [_intervention_out(i) for i in rows]


@router.post("/interventions/{iid}/complete", response_model=InterventionOut)
def complete_intervention(
    iid: int, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    i = db.get(Intervention, iid)
    if i is None or i.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Intervención no encontrada")
    i.completed = True
    db.commit()
    return _intervention_out(i)


@router.get("/cards")
def list_cards():
    return [{"type": k, **v} for k, v in CARDS.items()]


@router.get("/crisis-resources")
def crisis_resources():
    # Público a propósito: debe abrir aunque la sesión haya vencido.
    return CRISIS_RESOURCES
