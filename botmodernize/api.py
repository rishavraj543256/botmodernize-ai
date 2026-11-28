"""Session-isolated modernization demo. No uploads or generated-code execution."""
import hashlib
import json
import os
import secrets
import time
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import JSON, BigInteger, ForeignKey, String, create_engine, delete, func, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from botmodernize import core


class Base(DeclarativeBase):
    pass


class DemoSession(Base):
    __tablename__ = "demo_sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires: Mapped[int] = mapped_column(BigInteger, index=True)
    remaining: Mapped[int]


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    owner: Mapped[str] = mapped_column(ForeignKey("demo_sessions.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(40))
    details: Mapped[dict] = mapped_column(JSON)


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Validation(StrictBody):
    broken: bool = Field(default=False, strict=True)


class Decision(StrictBody):
    decision: Literal["approve", "reject"]
    comment: str = Field(default="", max_length=300)


class Roi(StrictBody):
    bots: int = Field(ge=1, le=10000)
    runs_per_month: int = Field(ge=1, le=10000)
    legacy_minutes: Decimal = Field(ge=0, le=100000, max_digits=10, decimal_places=3)
    new_minutes: Decimal = Field(ge=0, le=100000, max_digits=10, decimal_places=3)
    legacy_supervision_minutes: Decimal = Field(ge=0, le=100000, max_digits=10, decimal_places=3)
    new_supervision_minutes: Decimal = Field(ge=0, le=100000, max_digits=10, decimal_places=3)
    hourly_cost: Decimal = Field(ge=0, le=100000, max_digits=10, decimal_places=3)
    annual_infrastructure_cost: Decimal = Field(ge=0, le=1000000000, max_digits=13, decimal_places=3)
    investment: Decimal = Field(gt=0, le=1000000000, max_digits=13, decimal_places=3)
    annual_maintenance_cost: Decimal = Field(ge=0, le=1000000000, max_digits=13, decimal_places=3)


app = FastAPI(title="BotModernize AI", description="Deterministic synthetic modernization demonstration")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[value.strip() for value in os.getenv("CORS_ORIGINS", "").split(",") if value.strip()],
    allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"],
)
bearer = HTTPBearer(auto_error=False)


@lru_cache(maxsize=1)
def engine():
    return create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True, pool_size=4, max_overflow=0)


def database():
    with Session(engine()) as db:
        yield db


def identity(credential: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    if credential is None or not 32 <= len(credential.credentials) <= 64:
        raise HTTPException(401, "A demo session is required")
    return hashlib.sha256(credential.credentials.encode()).hexdigest()


def active(db: Session, owner: str, *, lock: bool = False) -> DemoSession:
    query = select(DemoSession).where(DemoSession.id == owner, DemoSession.expires > int(time.time()))
    session = db.scalar(query.with_for_update() if lock else query)
    if session is None:
        raise HTTPException(401, "Invalid or expired demo session")
    return session


def charge(session: DemoSession):
    if session.remaining <= 0:
        raise HTTPException(429, "Demo operation quota exhausted")
    session.remaining -= 1


def project(db: Session, owner: str, project_id: str, *, lock: bool = False):
    query = select(Project).where(Project.id == project_id, Project.owner == owner)
    item = db.scalar(query.with_for_update() if lock else query)
    if item is None:
        raise HTTPException(404, "Project not found")
    return item


def public(item: Project):
    return {"id": item.id, "status": item.status, **item.details}


def record(item: Project, action: str, **changes):
    version = changes.get("validation_version", item.details["validation_version"])
    event = {"action": action, "epoch": int(time.time()), "validation_version": version}
    if changes.get("approval"):
        event["decision_comment"] = changes["approval"]["comment"]
    history = [*item.details["audit"], event]
    item.details = {**item.details, **changes, "audit": history}


def result_fingerprint(result: dict) -> str:
    return hashlib.sha256(json.dumps(result, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@app.get("/ready")
def readiness(db: Session = Depends(database)):
    revision = db.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    return {"ready": True, "revision": revision}


@app.post("/demo/sessions", status_code=201)
def create_session(db: Session = Depends(database)):
    now = int(time.time())
    db.execute(text("SELECT pg_advisory_xact_lock(33848121)"))
    db.execute(delete(DemoSession).where(DemoSession.expires <= now))
    if db.scalar(select(func.count()).select_from(DemoSession)) >= 50:
        raise HTTPException(429, "Demo capacity reached")
    token = secrets.token_urlsafe(32)
    db.add(DemoSession(id=hashlib.sha256(token.encode()).hexdigest(), expires=now + 3600, remaining=14))
    db.commit()
    return {"token": token, "expires_in": 3600}


@app.get("/demo/projects")
def list_projects(owner: str = Depends(identity), db: Session = Depends(database)):
    active(db, owner)
    items = list(db.scalars(select(Project).where(Project.owner == owner).order_by(Project.id)))
    return {"items": [public(item) for item in items], "metrics": {
        "assessed": len(items),
        "validated": sum(bool(item.details.get("validation") and item.details["validation"]["passed"]) for item in items),
        "approval_count": sum(item.status in {"approved", "executed"} for item in items),
        "failed_validation": sum(event["action"] == "validation_failed" for item in items for event in item.details["audit"]),
        "executions": sum(event["action"] == "approved_execution" for item in items for event in item.details["audit"]),
    }}


@app.post("/demo/projects", status_code=201)
def create_project(owner: str = Depends(identity), db: Session = Depends(database)):
    session = active(db, owner, lock=True)
    if db.scalar(select(func.count()).select_from(Project).where(Project.owner == owner)) >= 3:
        raise HTTPException(429, "Demo project quota exhausted")
    charge(session)
    details = {"analysis": {"vba": core.analyze_vba(core.DEMO_VBA),
                            "workbook": core.analyze_workbook(core.demo_workbook())},
               "source": core.DEMO_VBA, "generated": core.compile_vba(core.DEMO_VBA),
               "validation": None, "validation_version": 0, "audit": []}
    item = Project(id=secrets.token_hex(16), owner=owner, status="converted", details=details)
    record(item, "analyzed_and_converted")
    db.add(item)
    db.commit()
    return public(item)


@app.get("/demo/projects/{project_id}")
def get_project(project_id: str, owner: str = Depends(identity), db: Session = Depends(database)):
    active(db, owner)
    return public(project(db, owner, project_id))


@app.post("/demo/projects/{project_id}/validate")
def validate(project_id: str, body: Validation, owner: str = Depends(identity), db: Session = Depends(database)):
    session = active(db, owner, lock=True)
    item = project(db, owner, project_id, lock=True)
    charge(session)
    result = core.run_demo(broken=body.broken)
    item.status = "validated" if result["passed"] else "review_required"
    record(item, "validation_passed" if result["passed"] else "validation_failed", validation=result,
           validation_fingerprint=result_fingerprint(result),
           validation_version=item.details["validation_version"] + 1, approval=None, execution=None)
    db.commit()
    return public(item)


@app.post("/demo/projects/{project_id}/decision")
def decide(project_id: str, body: Decision, owner: str = Depends(identity), db: Session = Depends(database)):
    session = active(db, owner, lock=True)
    item = project(db, owner, project_id, lock=True)
    if body.decision == "approve" and (item.status != "validated" or not item.details["validation"]["passed"]):
        raise HTTPException(409, "Passing parity is required before approval")
    if body.decision == "reject" and item.status not in {"validated", "review_required"}:
        raise HTTPException(409, "No validation is awaiting review")
    charge(session)
    item.status = "approved" if body.decision == "approve" else "rejected"
    record(item, item.status, approval={"decision": body.decision, "comment": body.comment.strip(),
                                       "validation_version": item.details["validation_version"]})
    db.commit()
    return public(item)


def approved(item: Project):
    approval = item.details.get("approval")
    if (item.status not in {"approved", "executed"} or not approval
            or approval["validation_version"] != item.details["validation_version"]):
        raise HTTPException(409, "Current validated version requires approval")


@app.post("/demo/projects/{project_id}/execute")
def execute(project_id: str, owner: str = Depends(identity), db: Session = Depends(database)):
    session = active(db, owner, lock=True)
    item = project(db, owner, project_id, lock=True)
    approved(item)
    if item.status == "executed":
        return public(item)
    charge(session)
    started = time.perf_counter()
    result = core.run_demo()
    if not result["passed"] or result_fingerprint(result) != item.details.get("validation_fingerprint"):
        raise HTTPException(409, "Current fixture parity differs from the approved validation")
    item.status = "executed"
    record(item, "approved_execution", execution={"passed": True, "duration_ms": round(1000 * (time.perf_counter() - started), 3),
                                                 "validation_version": item.details["validation_version"]})
    db.commit()
    return public(item)


@app.get("/demo/projects/{project_id}/package")
def download_package(project_id: str, owner: str = Depends(identity), db: Session = Depends(database)):
    session = active(db, owner, lock=True)
    item = project(db, owner, project_id, lock=True)
    approved(item)
    charge(session)
    if (item.details["generated"] != core.compile_vba(core.DEMO_VBA)
            or result_fingerprint(core.run_demo()) != item.details.get("validation_fingerprint")):
        raise HTTPException(409, "Current package differs from the approved validation")
    content = core.migration_package()
    db.commit()
    return Response(content, media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="botmodernize-migration.zip"',
                             "Cache-Control": "no-store"})


@app.get("/demo/projects/{project_id}/artifacts/{kind}")
def source_artifact(project_id: str, kind: Literal["source", "generated"], owner: str = Depends(identity),
                    db: Session = Depends(database)):
    active(db, owner)
    item = project(db, owner, project_id)
    filename = "legacy.bas" if kind == "source" else "migration.py"
    return Response(item.details[kind], media_type="text/plain",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"})


def rounded(value: Decimal):
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


@app.post("/demo/roi")
def calculate_roi(body: Roi):
    if body.legacy_supervision_minutes > body.legacy_minutes or body.new_supervision_minutes > body.new_minutes:
        raise HTTPException(422, "Supervision time cannot exceed processing time")
    annual_runs = body.bots * body.runs_per_month * 12
    processing = (body.legacy_minutes - body.new_minutes) * annual_runs / 60
    labor = (body.legacy_supervision_minutes - body.new_supervision_minutes) * annual_runs / 60
    benefit = labor * body.hourly_cost
    net = benefit - body.annual_infrastructure_cost - body.annual_maintenance_cost
    return {
        "annual_processing_hours_saved": rounded(processing),
        "annual_employee_hours_saved": rounded(labor),
        "annual_operational_benefit": rounded(benefit),
        "annual_net_benefit": rounded(net),
        "roi_percent": rounded((net - body.investment) * 100 / body.investment),
        "payback_months": rounded(body.investment * 12 / net) if net > 0 else None,
        "basis": "Illustrative first-year ROI after migration investment. Labor uses active supervision time.",
    }
