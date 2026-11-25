"""Équipes d'intervention et affectation des inspections (schéma version 4).

- Les équipes sont créées par l'utilisateur lui-même et n'appartiennent qu'à lui : aucune équipe
  ni aucun employé n'est prédéfini ou inventé.
- Une affectation relie une inspection à une équipe ; changer ou retirer l'affectation CLÔT
  l'affectation courante (``ended_at``) : l'historique n'est jamais supprimé.
- Affecter une inspection la passe au statut « assigned » (si elle n'est ni assignée ni résolue),
  avec une entrée d'historique ; le suivi continue ensuite par les statuts (resolved, …).
- Toutes les requêtes sont filtrées sur le propriétaire (``sub`` du jeton) ; une ressource d'un
  autre utilisateur répond 404.
- Base en version 2 ou 3 : 503 ``TEAMS_UNAVAILABLE`` (migration 3 -> 4 requise, non automatique).
"""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pydantic import Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from .auth import Principal, principal_dependency
from .db_models import Inspection, InspectionAssignment, StatusChange, Team
from .schemas import ErrorResponse, StrictModel

NAME_MIN, NAME_MAX = 2, 80


def teams_available(persistence):
    return getattr(persistence, "schema_version", 0) >= 4


def _aware(dt):
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _clean_name(value):
    name = " ".join(str(value).split())
    if not NAME_MIN <= len(name) <= NAME_MAX:
        raise ValueError(f"le nom doit contenir {NAME_MIN} à {NAME_MAX} caractères")
    if any(ord(c) < 32 or c in "<>" for c in name):
        raise ValueError("caractères non autorisés")
    return name


# ----------------------------------------------------------------------------- schémas
class TeamCreate(StrictModel):
    name: str

    @field_validator("name")
    @classmethod
    def _valid_name(cls, v):
        return _clean_name(v)


class TeamUpdate(StrictModel):
    name: Optional[str] = None
    active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def _valid_name(cls, v):
        return None if v is None else _clean_name(v)


class TeamOut(StrictModel):
    id: int
    name: str
    active: bool
    open_assignments: int = Field(ge=0)
    created_at: datetime
    updated_at: datetime


class TeamList(StrictModel):
    items: list[TeamOut]


class AssignmentRequest(StrictModel):
    team_id: Optional[int] = Field(
        description="Équipe à affecter ; null retire l'affectation"
    )
    note: Optional[str] = Field(default=None, max_length=1000)


class AssignmentOut(StrictModel):
    id: int
    team_id: int
    team_name: str
    assigned_by: str
    assigned_at: datetime
    ended_at: Optional[datetime] = None
    note: Optional[str] = None


class AssignmentState(StrictModel):
    inspection_id: int
    status: str
    current: Optional[AssignmentOut] = None
    history: list[AssignmentOut]


# ----------------------------------------------------------------------------- requêtes
def current_assignments(session, inspection_ids):
    """Affectation courante (non close) par inspection : {id: (team_id, team_name, assigned_at)}."""
    if not inspection_ids:
        return {}
    rows = session.execute(
        select(
            InspectionAssignment.inspection_id,
            Team.id,
            Team.name,
            InspectionAssignment.assigned_at,
        )
        .join(Team, Team.id == InspectionAssignment.team_id)
        .where(
            InspectionAssignment.inspection_id.in_(inspection_ids),
            InspectionAssignment.ended_at.is_(None),
        )
    )
    return {i: (t, n, _aware(at)) for i, t, n, at in rows}


def _assignment_out(a, team_name):
    return AssignmentOut(
        id=a.id,
        team_id=a.team_id,
        team_name=team_name,
        assigned_by=a.assigned_by,
        assigned_at=_aware(a.assigned_at),
        ended_at=_aware(a.ended_at),
        note=a.note,
    )


def _state(session, ins):
    rows = session.execute(
        select(InspectionAssignment, Team.name)
        .join(Team, Team.id == InspectionAssignment.team_id)
        .where(InspectionAssignment.inspection_id == ins.id)
        .order_by(
            InspectionAssignment.assigned_at.desc(), InspectionAssignment.id.desc()
        )
    ).all()
    history = [_assignment_out(a, name) for a, name in rows]
    current = next((h for h in history if h.ended_at is None), None)
    return AssignmentState(
        inspection_id=ins.id, status=ins.status, current=current, history=history
    )


# ----------------------------------------------------------------------------- routeur
def build_teams_router(api_error):
    current_principal = principal_dependency(api_error)
    errors = {c: {"model": ErrorResponse} for c in (401, 404, 409, 422, 503)}
    router = APIRouter(tags=["équipes"], dependencies=[Depends(current_principal)])

    def persistence_of(request):
        p = getattr(request.app.state, "persistence", None)
        if p is None:
            raise api_error(
                503,
                "PERSISTENCE_DISABLED",
                "La persistance n'est pas configurée.",
                None,
            )
        if not teams_available(p):
            raise api_error(
                503,
                "TEAMS_UNAVAILABLE",
                "La gestion des équipes nécessite le schéma de base version 4.",
                {
                    "schema_version": getattr(p, "schema_version", None),
                    "reason": "lancez « python -m backend.app.migrate apply » (sauvegarde "
                    "automatique) après autorisation",
                },
            )
        return p

    def own_team(session, team_id, principal):
        team = session.scalar(
            select(Team).where(Team.id == team_id, Team.owner_id == principal.user_id)
        )
        if team is None:
            raise api_error(
                404, "TEAM_NOT_FOUND", "Équipe introuvable.", {"id": team_id}
            )
        return team

    def own_inspection(session, inspection_id, principal):
        ins = session.scalar(
            select(Inspection).where(
                Inspection.id == inspection_id,
                Inspection.created_by == principal.user_id,
            )
        )
        if ins is None:
            raise api_error(
                404,
                "INSPECTION_NOT_FOUND",
                "Inspection introuvable.",
                {"id": inspection_id},
            )
        return ins

    def team_out(session, team):
        n = session.scalar(
            select(func.count(InspectionAssignment.id)).where(
                InspectionAssignment.team_id == team.id,
                InspectionAssignment.ended_at.is_(None),
            )
        )
        return TeamOut(
            id=team.id,
            name=team.name,
            active=team.active,
            open_assignments=n,
            created_at=_aware(team.created_at),
            updated_at=_aware(team.updated_at),
        )

    @router.get("/teams", response_model=TeamList, responses=errors)
    def list_teams(
        request: Request,
        include_inactive: bool = Query(False),
        principal: Principal = Depends(current_principal),
    ):
        p = persistence_of(request)
        with p.sessions() as session:
            q = select(Team).where(Team.owner_id == principal.user_id)
            if not include_inactive:
                q = q.where(Team.active.is_(True))
            teams = session.scalars(q.order_by(Team.name)).all()
            counts = dict(
                session.execute(
                    select(InspectionAssignment.team_id, func.count())
                    .where(
                        InspectionAssignment.team_id.in_([t.id for t in teams] or [0]),
                        InspectionAssignment.ended_at.is_(None),
                    )
                    .group_by(InspectionAssignment.team_id)
                ).all()
            )
            return TeamList(
                items=[
                    TeamOut(
                        id=t.id,
                        name=t.name,
                        active=t.active,
                        open_assignments=counts.get(t.id, 0),
                        created_at=_aware(t.created_at),
                        updated_at=_aware(t.updated_at),
                    )
                    for t in teams
                ]
            )

    @router.post("/teams", response_model=TeamOut, status_code=201, responses=errors)
    def create_team(
        request: Request,
        body: TeamCreate,
        principal: Principal = Depends(current_principal),
    ):
        p = persistence_of(request)
        with p.sessions() as session:
            team = Team(owner_id=principal.user_id, name=body.name, active=True)
            session.add(team)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise api_error(
                    409,
                    "TEAM_EXISTS",
                    "Une équipe porte déjà ce nom.",
                    {"name": body.name},
                )
            out = team_out(session, team)
        return JSONResponse(status_code=201, content=out.model_dump(mode="json"))

    @router.patch("/teams/{team_id}", response_model=TeamOut, responses=errors)
    def update_team(
        request: Request,
        team_id: int,
        body: TeamUpdate,
        principal: Principal = Depends(current_principal),
    ):
        p = persistence_of(request)
        fields = body.model_fields_set
        if not fields & {"name", "active"} or (
            "active" in fields and body.active is None
        ):
            raise api_error(
                422,
                "VALIDATION_ERROR",
                "Indiquez name et/ou active.",
                {"fields": sorted(fields)},
            )
        with p.sessions() as session:
            team = own_team(session, team_id, principal)
            if "name" in fields and body.name:
                team.name = body.name
            if "active" in fields:
                team.active = body.active
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise api_error(
                    409,
                    "TEAM_EXISTS",
                    "Une équipe porte déjà ce nom.",
                    {"name": body.name},
                )
            return team_out(session, team)

    @router.get(
        "/inspections/{inspection_id}/assignments",
        response_model=AssignmentState,
        responses=errors,
    )
    def get_assignments(
        request: Request,
        inspection_id: int,
        principal: Principal = Depends(current_principal),
    ):
        p = persistence_of(request)
        with p.sessions() as session:
            return _state(session, own_inspection(session, inspection_id, principal))

    @router.put(
        "/inspections/{inspection_id}/assignment",
        response_model=AssignmentState,
        responses=errors,
    )
    def set_assignment(
        request: Request,
        inspection_id: int,
        body: AssignmentRequest,
        principal: Principal = Depends(current_principal),
    ):
        p = persistence_of(request)
        now = datetime.now(timezone.utc)
        with p.sessions() as session:
            ins = own_inspection(session, inspection_id, principal)
            current = session.scalar(
                select(InspectionAssignment).where(
                    InspectionAssignment.inspection_id == ins.id,
                    InspectionAssignment.ended_at.is_(None),
                )
            )
            team = None
            if body.team_id is not None:
                team = own_team(session, body.team_id, principal)
                if not team.active:
                    raise api_error(
                        409,
                        "TEAM_INACTIVE",
                        "Cette équipe est désactivée.",
                        {"id": team.id},
                    )
            if current is not None and team is not None and current.team_id == team.id:
                return _state(
                    session, ins
                )  # déjà affectée à cette équipe : rien à faire
            if current is not None:
                current.ended_at = now
            if team is not None:
                session.add(
                    InspectionAssignment(
                        inspection_id=ins.id,
                        team_id=team.id,
                        assigned_by=principal.user_id,
                        assigned_at=now,
                        note=(body.note or None),
                    )
                )
                if ins.status not in ("assigned", "resolved"):
                    ins.history.append(
                        StatusChange(
                            field="status",
                            old_value=ins.status,
                            new_value="assigned",
                            comment=f"assigned to team « {team.name} »",
                            changed_by=principal.user_id,
                        )
                    )
                    ins.status = "assigned"
            session.commit()
            session.refresh(ins)
            return _state(session, ins)

    return router
