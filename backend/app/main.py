"""KALAM KAVALAN — FastAPI Backend Application.

Event-Aware Agentic AI for Cyber Patrolling and Digital Intelligence.
Provides documented REST APIs for all 15 operational modules, WebSocket
live event streaming, LangGraph multi-agent orchestration, explainable
scoring, evaluation harness, RAG intelligence copilot, PDF reporting,
and the interactive flagship demonstration scenario.
"""
from __future__ import annotations

import asyncio
import csv
import io
import json
import sys
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents.llm_provider import generate_grounded_summary, get_provider_status
from agents.workflow import AGENT_REGISTRY, run_kavalan_graph
from datasets.generate_dataset import EVENTS_CATALOG, generate_dataset
from ml.evaluator import run_patrol_evaluation
from ml.multilingual import extract_claims, get_nlp_backend_info, mask_pii
from ml.ocr import extract_text_from_file, get_ocr_status
from ml.scoring import score_content, select_effective_notice, verify_claim_against_notice

from .config import settings
from .database import Base, SessionLocal, engine, get_db
from .init_db import seed_database
from .models import (
    AgentExecution,
    Alert,
    AuditLog,
    AwarenessDraft,
    Campaign,
    CampaignRelationship,
    ContentRecord,
    DataSource,
    Event,
    EventCategory,
    EvidenceRecord,
    ExtractedClaim,
    Feedback,
    Forecast,
    OfficerReview,
    OfficialNotice,
    PatrolPlan,
    PatrolTask,
    Report,
    Role,
    SystemSetting,
    ThreatAssessment,
    User,
)
from .pdf_generator import generate_intelligence_pdf
from .security import (
    check_rate_limit,
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_totp_secret,
    get_current_user,
    hash_password,
    log_audit,
    require_roles,
    sha256_integrity,
    verify_password,
    verify_totp,
)
from .ws import ws_manager

app = FastAPI(
    title="KALAM KAVALAN API",
    description="Event-Aware Agentic AI for Cyber Patrolling and Digital Intelligence",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Runtime patrol state
PATROL_STATE: dict[str, Any] = {
    "status": "Running",  # Running | Paused | Stopped
    "started_at": datetime.now(timezone.utc).isoformat(),
    "last_updated": datetime.now(timezone.utc).isoformat(),
    "active_plan_code": "PLAN-2026-ADAPT-02",
}

ALLOWED_UPLOAD_EXTS = {".txt", ".csv", ".json", ".png", ".jpg", ".jpeg", ".webp", ".pdf"}


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)
    seed_database(force_reset=False)


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------
def _serialize_dt(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.isoformat()
    return str(val)


def _get_thresholds(db: Session) -> dict[str, int]:
    st = db.query(SystemSetting).filter_by(key="risk_thresholds").first()
    if st and isinstance(st.value, dict):
        return {
            "moderate": int(st.value.get("moderate", 25)),
            "high": int(st.value.get("high", 50)),
            "critical": int(st.value.get("critical", 75)),
        }
    return {"moderate": 25, "high": 50, "critical": 75}


def _notices_as_dicts(db: Session) -> list[dict[str, Any]]:
    rows = db.query(OfficialNotice).all()
    return [
        {
            "reference_code": n.reference_code,
            "event_code": n.event_code,
            "title": n.title,
            "official_fee": n.official_fee,
            "official_url": n.official_url,
            "effective_from": _serialize_dt(n.effective_from),
            "notice_text": n.notice_text,
            "version": n.version,
        }
        for n in rows
    ]


# ------------------------------------------------------------------
# Health & WebSocket
# ------------------------------------------------------------------
@app.get("/api/v1/health")
def health(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {
        "status": "operational",
        "service": settings.APP_NAME,
        "database_connected": True,
        "records": db.query(func.count(ContentRecord.id)).scalar() or 0,
        "ai_provider": get_provider_status(),
        "nlp_backend": get_nlp_backend_info(),
        "ocr_status": get_ocr_status(),
        "redis_configured": bool(settings.REDIS_URL),
        "patrol_status": PATROL_STATE["status"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.websocket("/ws/live")
async def websocket_endpoint(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        await ws.send_text(json.dumps({
            "type": "connected",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": {"patrol_status": PATROL_STATE["status"], "message": "Connected to KALAM KAVALAN live event stream."},
        }))
        while True:
            data = await ws.receive_text()
            if data == "ping":
                await ws.send_text(json.dumps({"type": "pong", "timestamp": datetime.now(timezone.utc).isoformat()}))
    except WebSocketDisconnect:
        await ws_manager.disconnect(ws)
    except Exception:
        await ws_manager.disconnect(ws)


# ------------------------------------------------------------------
# Authentication & RBAC
# ------------------------------------------------------------------
class LoginRequest(BaseModel):
    username: str
    password: str
    totp_code: Optional[str] = None


class RefreshRequest(BaseModel):
    refresh_token: str


@app.post("/api/v1/auth/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    check_rate_limit(request)
    user = db.query(User).filter(
        or_(User.username == payload.username.strip(), User.email == payload.username.strip()),
        User.is_active == True,  # noqa: E712
    ).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        log_audit(db, payload.username, "login_failed", "auth", payload.username, status_label="denied",
                  ip_address=request.client.host if request.client else "local")
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    if user.mfa_enabled:
        if not payload.totp_code or not verify_totp(user.mfa_secret, payload.totp_code):
            raise HTTPException(status_code=401, detail="Valid 6-digit MFA code required.")

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    role_name = user.role.name if user.role else "Read-only"
    perms = [p.code for p in (user.role.permissions if user.role else [])]
    log_audit(db, user, "login_success", "auth", user.username, {"role": role_name},
              ip_address=request.client.host if request.client else "local")

    return {
        "access_token": create_access_token(user),
        "refresh_token": create_refresh_token(user),
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "badge_code": user.badge_code,
            "role": role_name,
            "permissions": perms,
            "mfa_enabled": user.mfa_enabled,
        },
    }


@app.post("/api/v1/auth/refresh")
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    data = decode_token(payload.refresh_token)
    if data.get("typ") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token.")
    user = db.query(User).filter(User.username == data.get("sub"), User.is_active == True).first()  # noqa: E712
    if not user:
        raise HTTPException(status_code=401, detail="User inactive or not found.")
    return {"access_token": create_access_token(user), "token_type": "bearer"}


@app.get("/api/v1/auth/me")
def get_me(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "badge_code": user.badge_code,
        "role": user.role.name if user.role else "Read-only",
        "permissions": [p.code for p in (user.role.permissions if user.role else [])],
        "mfa_enabled": user.mfa_enabled,
        "last_login_at": _serialize_dt(user.last_login_at),
    }


@app.post("/api/v1/auth/mfa/setup")
def mfa_setup(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    secret = generate_totp_secret()
    user.mfa_secret = secret
    user.mfa_enabled = True
    db.commit()
    log_audit(db, user, "mfa_enabled", "user", user.username)
    return {
        "mfa_enabled": True,
        "secret": secret,
        "otpauth_uri": f"otpauth://totp/KALAM_KAVALAN:{user.username}?secret={secret}&issuer=KALAM_KAVALAN",
    }


@app.post("/api/v1/auth/mfa/disable")
def mfa_disable(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.mfa_enabled = False
    user.mfa_secret = ""
    db.commit()
    log_audit(db, user, "mfa_disabled", "user", user.username)
    return {"mfa_enabled": False}


# ------------------------------------------------------------------
# 01. Command Centre Dashboard (100% computed from stored records)
# ------------------------------------------------------------------
@app.get("/api/v1/dashboard")
def get_dashboard(
    days: int = Query(30, ge=1, le=365),
    demo_only: Optional[bool] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cq = db.query(ContentRecord)
    aq = db.query(Alert)
    if demo_only is not None:
        cq = cq.filter(ContentRecord.is_demo_data == demo_only)
        aq = aq.filter(Alert.is_demo_data == demo_only)

    total_content = cq.count()
    all_contents = cq.all()
    all_alerts = aq.all()

    potential_threats = sum(1 for c in all_contents if c.risk_score >= 50)
    high_priority_alerts = sum(1 for a in all_alerts if a.risk_level in ("High", "Critical"))
    pending_reviews = sum(1 for a in all_alerts if a.status in ("New Alert", "Evidence Collection", "AI Verification", "Officer Review"))
    verified_incidents = sum(1 for a in all_alerts if a.decision == "Confirmed misleading claim")
    active_campaigns = db.query(func.count(Campaign.id)).filter(Campaign.status.in_(["Active", "Under Review"])).scalar() or 0
    active_tasks = db.query(func.count(PatrolTask.id)).filter(PatrolTask.status.in_(["Running", "Scheduled"])).scalar() or 0
    upcoming_events = db.query(Event).order_by(Event.start_date.asc()).all()

    # Threat detection timeline (grouped by date)
    timeline_map: dict[str, dict[str, Any]] = defaultdict(lambda: {"date": "", "total": 0, "high_risk": 0, "verified": 0})
    for c in all_contents:
        day_key = c.observed_at.strftime("%Y-%m-%d") if c.observed_at else "2026-12-20"
        timeline_map[day_key]["date"] = day_key
        timeline_map[day_key]["total"] += 1
        if c.risk_score >= 50:
            timeline_map[day_key]["high_risk"] += 1
        if c.verification_status == "Verified Consistent":
            timeline_map[day_key]["verified"] += 1
    timeline = sorted(timeline_map.values(), key=lambda x: x["date"])

    # Category distribution
    cat_counter = Counter(c.detected_fraud_category for c in all_contents if c.detected_fraud_category not in ("None", "Unverified"))
    categories = [{"category": k, "count": v} for k, v in cat_counter.most_common(8)]

    # Language breakdown
    lang_counter = Counter(c.language_label for c in all_contents)
    languages = [{"language": k, "count": v} for k, v in lang_counter.items()]

    # District-level aggregated risk
    dist_map: dict[str, dict[str, Any]] = defaultdict(lambda: {"district": "", "total": 0, "threats": 0, "risk_sum": 0.0})
    for c in all_contents:
        d = c.district or "Chennai"
        dist_map[d]["district"] = d
        dist_map[d]["total"] += 1
        dist_map[d]["risk_sum"] += c.risk_score
        if c.risk_score >= 50:
            dist_map[d]["threats"] += 1
    district_risk = sorted(
        [
            {
                "district": v["district"],
                "total": v["total"],
                "threats": v["threats"],
                "avg_risk": round(v["risk_sum"] / max(1, v["total"]), 1),
            }
            for v in dist_map.values()
        ],
        key=lambda x: x["threats"],
        reverse=True,
    )

    # Response time statistics from resolved alerts
    resp_times = [a.response_time_minutes for a in all_alerts if a.response_time_minutes is not None]
    avg_resp = round(sum(resp_times) / len(resp_times), 1) if resp_times else 0.0
    min_resp = round(min(resp_times), 1) if resp_times else 0.0
    max_resp = round(max(resp_times), 1) if resp_times else 0.0

    # Agent health
    agent_health = []
    for meta in AGENT_REGISTRY:
        last_exec = (
            db.query(AgentExecution)
            .filter_by(agent_id=meta["agent_id"])
            .order_by(desc(AgentExecution.executed_at))
            .first()
        )
        agent_health.append({
            "agent_id": meta["agent_id"],
            "name": meta["name"],
            "status": last_exec.status if last_exec else "idle",
            "last_duration_ms": last_exec.duration_ms if last_exec else 0.0,
            "last_executed_at": _serialize_dt(last_exec.executed_at) if last_exec else None,
        })

    # Live feed (latest 10 content records)
    live_feed = [
        {
            "content_id": c.content_id,
            "timestamp": _serialize_dt(c.observed_at),
            "language_label": c.language_label,
            "event_name": c.event_name,
            "district": c.district,
            "detected_fraud_category": c.detected_fraud_category,
            "risk_score": c.risk_score,
            "risk_level": c.risk_level,
            "verification_status": c.verification_status,
            "is_demo_data": c.is_demo_data,
        }
        for c in cq.order_by(desc(ContentRecord.observed_at)).limit(10).all()
    ]

    recent_decisions = [
        {
            "alert_code": r.alert_code,
            "reviewer_name": r.reviewer_name,
            "decision": r.decision,
            "comments": r.comments,
            "created_at": _serialize_dt(r.created_at),
        }
        for r in db.query(OfficerReview).order_by(desc(OfficerReview.created_at)).limit(6).all()
    ]

    sources = [
        {
            "source_code": s.source_code,
            "name": s.name,
            "source_type": s.source_type,
            "availability_status": s.availability_status,
            "records_ingested": s.records_ingested,
            "last_successful_check": _serialize_dt(s.last_successful_check),
            "error_message": s.error_message,
        }
        for s in db.query(DataSource).all()
    ]

    return {
        "kpis": {
            "total_content_analysed": total_content,
            "active_patrol_tasks": active_tasks,
            "potential_threats_detected": potential_threats,
            "high_priority_alerts": high_priority_alerts,
            "pending_officer_reviews": pending_reviews,
            "verified_incidents": verified_incidents,
            "active_campaigns": active_campaigns,
            "upcoming_events": len(upcoming_events),
        },
        "timeline": timeline,
        "categories": categories,
        "languages": languages,
        "district_risk": district_risk,
        "live_feed": live_feed,
        "upcoming_events": [
            {
                "event_code": e.event_code,
                "name": e.name,
                "category_name": e.category_name,
                "start_date": e.start_date,
                "end_date": e.end_date,
                "risk_score": e.risk_score,
                "patrol_priority": e.patrol_priority,
                "districts": e.districts,
            }
            for e in upcoming_events[:6]
        ],
        "agent_health": agent_health,
        "recent_decisions": recent_decisions,
        "response_stats": {
            "avg_minutes": avg_resp,
            "min_minutes": min_resp,
            "max_minutes": max_resp,
            "resolved_count": len(resp_times),
        },
        "data_sources": sources,
        "patrol_status": PATROL_STATE["status"],
        "is_demo_dataset_active": True,
        "prototype_notice": "Risk bands are prototype thresholds requiring field validation. Aggregated figures reflect stored synthetic demonstration records.",
    }


# ------------------------------------------------------------------
# 02. Live Cyber Patrol
# ------------------------------------------------------------------
class PatrolActionRequest(BaseModel):
    action: str  # start | pause | resume | stop


class CreateTaskRequest(BaseModel):
    event_code: Optional[str] = None
    source_name: str = "Approved Public Feed"
    priority: str = "High"
    checks_allocated: int = Field(default=15, ge=1, le=200)
    interval_minutes: int = Field(default=20, ge=5, le=240)
    rationale: str = ""


class SubmitMessageRequest(BaseModel):
    text: str = Field(min_length=5, max_length=5000)
    source_category: str = "Submitted Scam Message"
    event_code: Optional[str] = None
    district: str = "Chennai"
    official_ref: Optional[str] = ""


@app.get("/api/v1/patrol/status")
def patrol_status(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    tasks = db.query(PatrolTask).order_by(desc(PatrolTask.created_at)).all()
    active_plan = db.query(PatrolPlan).filter_by(status="Active").order_by(desc(PatrolPlan.created_at)).first()
    prev_plan = db.query(PatrolPlan).filter_by(plan_code=active_plan.previous_plan_code).first() if active_plan and active_plan.previous_plan_code else None
    return {
        "patrol_state": PATROL_STATE,
        "active_plan": {
            "plan_code": active_plan.plan_code,
            "name": active_plan.name,
            "mode": active_plan.mode,
            "total_budget": active_plan.total_budget,
            "baseline_reserved": active_plan.baseline_reserved,
            "allocations": active_plan.allocations,
            "change_reason": active_plan.change_reason,
            "officer_override": active_plan.officer_override,
            "override_note": active_plan.override_note,
            "coverage_pct": active_plan.coverage_pct,
            "created_at": _serialize_dt(active_plan.created_at),
        } if active_plan else None,
        "previous_plan": {
            "plan_code": prev_plan.plan_code,
            "name": prev_plan.name,
            "mode": prev_plan.mode,
            "total_budget": prev_plan.total_budget,
            "allocations": prev_plan.allocations,
            "coverage_pct": prev_plan.coverage_pct,
        } if prev_plan else None,
        "tasks": [
            {
                "id": t.id,
                "task_code": t.task_code,
                "event_code": t.event_code,
                "source_name": t.source_name,
                "priority": t.priority,
                "status": t.status,
                "assigned_agent": t.assigned_agent,
                "checks_allocated": t.checks_allocated,
                "checks_completed": t.checks_completed,
                "interval_minutes": t.interval_minutes,
                "rationale": t.rationale,
                "created_at": _serialize_dt(t.created_at),
            }
            for t in tasks
        ],
    }


@app.post("/api/v1/patrol/control")
async def control_patrol(
    payload: PatrolActionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Supervisor", "Analyst")),
):
    action = payload.action.lower()
    mapping = {"start": "Running", "resume": "Running", "pause": "Paused", "stop": "Stopped"}
    if action not in mapping:
        raise HTTPException(status_code=400, detail="Action must be start, pause, resume, or stop.")
    PATROL_STATE["status"] = mapping[action]
    PATROL_STATE["last_updated"] = datetime.now(timezone.utc).isoformat()
    log_audit(db, user, f"patrol_{action}", "patrol", "controller", {"new_status": PATROL_STATE["status"]})
    await ws_manager.broadcast("patrol_state", PATROL_STATE)
    return {"patrol_state": PATROL_STATE}


@app.post("/api/v1/patrol/tasks")
async def create_patrol_task(
    payload: CreateTaskRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Supervisor", "Analyst")),
):
    active_plan = db.query(PatrolPlan).filter_by(status="Active").first()
    code = f"TSK-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    task = PatrolTask(
        task_code=code,
        plan_id=active_plan.id if active_plan else None,
        event_code=payload.event_code,
        source_name=payload.source_name,
        priority=payload.priority,
        status="Running" if PATROL_STATE["status"] == "Running" else "Scheduled",
        assigned_agent="AGT-04",
        checks_allocated=payload.checks_allocated,
        checks_completed=0,
        interval_minutes=payload.interval_minutes,
        rationale=payload.rationale or "Officer-created targeted patrol task.",
        started_at=datetime.now(timezone.utc),
    )
    db.add(task)
    db.commit()
    log_audit(db, user, "patrol_task_created", "patrol_task", code, {"event_code": payload.event_code})
    await ws_manager.broadcast("patrol_task_created", {"task_code": code, "status": task.status})
    return {"task_code": code, "status": task.status}


class OverridePlanRequest(BaseModel):
    allocations: list[dict[str, Any]]
    override_note: str


@app.post("/api/v1/patrol/override")
def override_patrol_plan(
    payload: OverridePlanRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Supervisor")),
):
    plan = db.query(PatrolPlan).filter_by(status="Active").first()
    if not plan:
        raise HTTPException(status_code=404, detail="No active patrol plan.")
    plan.allocations = payload.allocations
    plan.officer_override = True
    plan.override_note = payload.override_note
    db.commit()
    log_audit(db, user, "patrol_plan_override", "patrol_plan", plan.plan_code, {"note": payload.override_note})
    return {"plan_code": plan.plan_code, "officer_override": True}


@app.post("/api/v1/patrol/rebalance")
def rebalance_patrol_plan(
    total_budget: int = Query(120, ge=40, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Supervisor", "Analyst")),
):
    old = db.query(PatrolPlan).filter_by(status="Active").first()
    if old:
        old.status = "Superseded"
    events = db.query(Event).all()
    baseline = max(1, int(round(total_budget * 0.20)))
    pool = total_budget - baseline
    weights = [max(10.0, float(e.risk_score)) for e in events]
    w_sum = sum(weights) or 1.0
    allocs = []
    used = 0
    for idx, (e, w) in enumerate(zip(events, weights)):
        slots = int(round((w / w_sum) * pool)) if idx < len(events) - 1 else max(1, pool - used)
        used += slots
        allocs.append({
            "event_code": e.event_code,
            "event_name": e.name,
            "risk_prior": e.risk_score,
            "slots": slots,
            "previous_slots": 12,
            "interval_min": 15 if e.risk_score >= 80 else (30 if e.risk_score >= 65 else 60),
            "reason": f"Weighted by event risk ({e.risk_score:.0f}/100) within fixed budget.",
        })
    new_code = f"PLAN-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    new_plan = PatrolPlan(
        plan_code=new_code,
        name="Rebalanced Event-Aware Patrol Plan",
        mode="Adaptive",
        status="Active",
        total_budget=total_budget,
        baseline_reserved=baseline,
        allocations=allocs,
        change_reason=f"Dynamic rebalance executed inside fixed budget ({total_budget}); {baseline} slots reserved for unrelated baseline feeds.",
        previous_plan_code=old.plan_code if old else None,
        coverage_pct=95.0,
        created_by=user.id,
    )
    db.add(new_plan)
    db.commit()
    log_audit(db, user, "patrol_rebalanced", "patrol_plan", new_code, {"total_budget": total_budget})
    return {"plan_code": new_code, "total_budget": total_budget, "baseline_reserved": baseline, "allocations": allocs}


@app.get("/api/v1/content")
def list_content(
    search: str = "",
    language: str = "",
    risk_level: str = "",
    verification_status: str = "",
    event_code: str = "",
    district: str = "",
    category: str = "",
    sort_by: str = "observed_at",
    sort_dir: str = "desc",
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = db.query(ContentRecord)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(ContentRecord.content_id.ilike(like), ContentRecord.sanitized_text.ilike(like), ContentRecord.event_name.ilike(like), ContentRecord.district.ilike(like)))
    if language:
        q = q.filter(ContentRecord.language == language)
    if risk_level:
        q = q.filter(ContentRecord.risk_level == risk_level)
    if verification_status:
        q = q.filter(ContentRecord.verification_status == verification_status)
    if event_code:
        q = q.filter(ContentRecord.event_code == event_code)
    if district:
        q = q.filter(ContentRecord.district == district)
    if category:
        q = q.filter(ContentRecord.detected_fraud_category == category)

    total = q.count()
    sort_col = {
        "observed_at": ContentRecord.observed_at,
        "risk_score": ContentRecord.risk_score,
        "language": ContentRecord.language,
        "content_id": ContentRecord.content_id,
    }.get(sort_by, ContentRecord.observed_at)
    q = q.order_by(desc(sort_col) if sort_dir == "desc" else sort_col.asc())
    rows = q.offset((page - 1) * page_size).limit(page_size).all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": c.id,
                "content_id": c.content_id,
                "timestamp": _serialize_dt(c.observed_at),
                "source_category": c.source_category,
                "language": c.language,
                "language_label": c.language_label,
                "event_code": c.event_code,
                "event_name": c.event_name,
                "district": c.district,
                "preview": mask_pii(c.sanitized_text[:200]),
                "raw_text": c.sanitized_text,
                "injection_detected": c.injection_detected,
                "payment_url_masked": c.payment_url_masked,
                "payment_ref_hash": c.payment_ref_hash,
                "detected_fraud_category": c.detected_fraud_category,
                "risk_score": c.risk_score,
                "risk_level": c.risk_level,
                "confidence": c.confidence,
                "verification_status": c.verification_status,
                "assigned_agent": c.assigned_agent,
                "campaign_code": c.campaign_code,
                "evidence_available": c.evidence_available,
                "is_demo_data": c.is_demo_data,
                "is_flagship": c.is_flagship,
            }
            for c in rows
        ],
    }


@app.get("/api/v1/content/{content_id}/detail")
def get_content_detail(content_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    c = db.query(ContentRecord).filter_by(content_id=content_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Content record not found.")
    claim = db.query(ExtractedClaim).filter_by(content_record_id=c.id).first()
    ta = db.query(ThreatAssessment).filter_by(content_record_id=c.id).first()
    notice = db.query(OfficialNotice).filter_by(reference_code=ta.official_notice_ref).first() if (ta and ta.official_notice_ref) else None
    return {
        "content": {
            "content_id": c.content_id,
            "timestamp": _serialize_dt(c.observed_at),
            "source_category": c.source_category,
            "language": c.language,
            "language_label": c.language_label,
            "event_code": c.event_code,
            "event_name": c.event_name,
            "district": c.district,
            "sanitized_text": c.sanitized_text,
            "injection_detected": c.injection_detected,
            "payment_url_masked": c.payment_url_masked,
            "payment_ref_hash": c.payment_ref_hash,
            "risk_score": c.risk_score,
            "risk_level": c.risk_level,
            "confidence": c.confidence,
            "verification_status": c.verification_status,
            "campaign_code": c.campaign_code,
            "is_demo_data": c.is_demo_data,
        },
        "extracted_claim": {
            "claimed_fee": claim.claimed_fee,
            "claims_free": claim.claims_free,
            "official_ref": claim.official_ref,
            "upi_detected": claim.upi_detected,
            "urgency_hits": claim.urgency_hits,
            "impersonation_hits": claim.impersonation_hits,
            "concepts": claim.concepts,
        } if claim else None,
        "threat_assessment": {
            "risk_score": ta.risk_score,
            "risk_level": ta.risk_level,
            "confidence": ta.confidence,
            "breakdown": ta.breakdown,
            "discrepancies": ta.discrepancies,
            "anomaly_score": ta.anomaly_score,
            "is_anomaly": ta.is_anomaly,
            "shap_method": ta.shap_method,
            "prototype_notice": ta.prototype_notice,
        } if ta else None,
        "official_notice": {
            "reference_code": notice.reference_code,
            "title": notice.title,
            "official_fee": notice.official_fee,
            "official_url": notice.official_url,
            "notice_text": notice.notice_text,
            "effective_from": _serialize_dt(notice.effective_from),
            "version": notice.version,
        } if notice else None,
    }


@app.post("/api/v1/content/submit")
async def submit_message(
    payload: SubmitMessageRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Supervisor", "Analyst")),
):
    ext = extract_claims(payload.text, official_ref_hint=payload.official_ref or "")
    evt_code = payload.event_code or "EVT-TN-PONGAL-2027"
    evt = db.query(Event).filter_by(event_code=evt_code).first()
    notices = _notices_as_dicts(db)
    notice = select_effective_notice(notices, evt_code)
    ver = verify_claim_against_notice(ext, notice)
    th = _get_thresholds(db)
    sc = score_content(
        extracted=ext,
        verification=ver,
        event_risk_prior=float(evt.risk_score if evt else 55),
        days_to_event=5,
        cluster_size=1,
        source_category=payload.source_category,
        thresholds=th,
    )
    cid = f"CNT-SUB-{uuid.uuid4().hex[:6].upper()}"
    cr = ContentRecord(
        content_id=cid,
        source_category=payload.source_category,
        event_code=evt_code,
        event_name=evt.name if evt else "",
        language=ext["language"],
        language_label=ext["language_label"],
        district=payload.district,
        raw_text=payload.text,
        sanitized_text=ext["sanitized_text"],
        injection_detected=ext["injection_detected"],
        payment_url_masked=ext["payment_url_masked"],
        payment_ref_hash=ext["payment_ref_hash"],
        detected_fraud_category="Unauthorized Fee" if ver.get("fee_discrepancy") else ("Unverified" if not ver["has_notice"] else "None"),
        risk_score=sc["risk_score"],
        risk_level=sc["risk_level"],
        confidence=sc["confidence"],
        verification_status=ver["status"],
        assigned_agent="AGT-07",
        is_demo_data=False,
        evidence_available=True,
        observed_at=datetime.now(timezone.utc),
    )
    db.add(cr)
    db.flush()
    db.add(ExtractedClaim(
        content_record_id=cr.id,
        claimed_fee=ext["claimed_fee"],
        claims_free=ext["claims_free"],
        official_ref=ext["official_ref"],
        payment_ref_hash=ext["payment_ref_hash"],
        upi_detected=ext["upi_detected"],
        urgency_hits=ext["urgency_hits"],
        impersonation_hits=ext["impersonation_hits"],
        concepts=ext["concepts"],
        concept_counts=ext["concept_counts"],
    ))
    db.add(ThreatAssessment(
        content_record_id=cr.id,
        risk_score=sc["risk_score"],
        risk_level=sc["risk_level"],
        confidence=sc["confidence"],
        breakdown=sc["breakdown"],
        discrepancies=ver["discrepancies"],
        official_notice_ref=ver.get("official_ref"),
        prototype_notice=sc["prototype_thresholds_note"],
    ))
    db.add(EvidenceRecord(
        evidence_code=f"EVD-{uuid.uuid4().hex[:6].upper()}",
        content_id=cid,
        content_type=payload.source_category,
        original_material=payload.text,
        extracted_text=ext["sanitized_text"],
        source_reference=payload.source_category,
        integrity_hash_sha256=sha256_integrity(payload.text),
        verification_results=ver,
        officer_annotations=[{"author": user.full_name, "note": "Submitted via Live Cyber Patrol intake.", "ts": datetime.now(timezone.utc).isoformat()}],
        access_history=[{"actor": user.username, "action": "submitted", "ts": datetime.now(timezone.utc).isoformat()}],
        is_demo_data=False,
    ))
    if sc["requires_human_review"]:
        db.add(Alert(
            alert_code=f"ALT-{uuid.uuid4().hex[:6].upper()}",
            title=f"Submitted Claim Flagged — {evt.name if evt else evt_code}",
            event_code=evt_code,
            content_id=cid,
            official_notice_ref=ver.get("official_ref"),
            district=payload.district,
            fraud_category=cr.detected_fraud_category,
            risk_score=sc["risk_score"],
            risk_level=sc["risk_level"],
            confidence=sc["confidence"],
            status="New Alert",
            summary=ver.get("summary", ""),
            explanation=f"Automated analysis scored {sc['risk_score']}/100 (human review required).",
            discrepancy_summary=ver.get("discrepancies", []),
            is_demo_data=False,
        ))
    db.commit()
    log_audit(db, user, "content_submitted", "content_record", cid, {"risk_score": sc["risk_score"], "language": ext["language"]})
    await ws_manager.broadcast("content_analyzed", {"content_id": cid, "risk_score": sc["risk_score"], "risk_level": sc["risk_level"]})
    return {"content_id": cid, "extracted": ext, "verification": ver, "scoring": sc}


@app.post("/api/v1/content/upload")
async def upload_artifact(
    file: UploadFile = File(...),
    event_code: str = Form("EVT-TN-PONGAL-2027"),
    district: str = Form("Chennai"),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Supervisor", "Analyst")),
):
    ext_suffix = Path(file.filename or "").suffix.lower()
    if ext_suffix not in ALLOWED_UPLOAD_EXTS:
        raise HTTPException(status_code=400, detail=f"File type '{ext_suffix}' not permitted. Allowed: {', '.join(sorted(ALLOWED_UPLOAD_EXTS))}")

    data = await file.read()
    if len(data) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.")

    digest = sha256_integrity(data)
    safe_name = f"{uuid.uuid4().hex[:10]}{ext_suffix}"
    dest = settings.UPLOAD_DIR / safe_name
    dest.write_bytes(data)

    ocr_res = extract_text_from_file(dest, file.content_type or "")
    text_body = ocr_res.get("extracted_text") or f"Uploaded artifact: {file.filename} (SHA-256: {digest[:16]}...)"
    extracted = extract_claims(text_body)
    cid = f"CNT-UPL-{uuid.uuid4().hex[:6].upper()}"
    ev_code = f"EVD-{uuid.uuid4().hex[:6].upper()}"

    ev = EvidenceRecord(
        evidence_code=ev_code,
        content_id=cid,
        content_type=f"Uploaded {ext_suffix.lstrip('.').upper()}",
        original_filename=file.filename or safe_name,
        stored_path=str(dest),
        original_material=f"[Binary/File artifact: {file.filename}, {len(data)} bytes]",
        extracted_text=extracted["sanitized_text"],
        source_reference="Uploaded Screenshot OCR" if ext_suffix in (".png", ".jpg", ".jpeg", ".webp") else "Uploaded Document",
        integrity_hash_sha256=digest,
        verification_results={"ocr_status": ocr_res},
        officer_annotations=[{"author": user.full_name, "note": ocr_res.get("note", "Artifact uploaded and hashed."), "ts": datetime.now(timezone.utc).isoformat()}],
        access_history=[{"actor": user.username, "action": "uploaded", "ts": datetime.now(timezone.utc).isoformat()}],
        is_demo_data=False,
    )
    db.add(ev)
    db.commit()
    log_audit(db, user, "artifact_uploaded", "evidence", ev_code, {"filename": file.filename, "sha256": digest[:16]})
    return {"evidence_code": ev_code, "content_id": cid, "sha256": digest, "ocr": ocr_res, "extracted": extracted}


@app.get("/api/v1/content/export")
def export_content_csv(db: Session = Depends(get_db), user: User = Depends(require_roles("Administrator", "Supervisor", "Analyst"))):
    rows = db.query(ContentRecord).order_by(desc(ContentRecord.observed_at)).limit(500).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["content_id", "timestamp", "source_category", "language", "event_code", "district", "risk_score", "risk_level", "verification_status", "redacted_text"])
    for c in rows:
        writer.writerow([
            c.content_id, _serialize_dt(c.observed_at), c.source_category, c.language,
            c.event_code, c.district, c.risk_score, c.risk_level, c.verification_status,
            mask_pii(c.sanitized_text),
        ])
    buf.seek(0)
    log_audit(db, user, "content_exported_redacted", "content_record", "batch", {"count": len(rows)})
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=kalam_kavalan_redacted_export.csv"},
    )


# ------------------------------------------------------------------
# 03. Event Intelligence Engine
# ------------------------------------------------------------------
class EventUpsertRequest(BaseModel):
    event_code: Optional[str] = None
    name: str = Field(min_length=3, max_length=180)
    category_name: str
    start_date: str
    end_date: str
    districts: list[str] = []
    official_reference: str = ""
    associated_fraud_categories: list[str] = []
    risk_score: float = Field(default=60.0, ge=0, le=100)
    patrol_priority: str = "High"
    verification_status: str = "Verified"
    risk_explanation: str = ""


@app.get("/api/v1/events")
def list_events(category: str = "", search: str = "", db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Event)
    if category:
        q = q.filter(Event.category_name == category)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(Event.name.ilike(like), Event.event_code.ilike(like), Event.official_reference.ilike(like)))
    events = q.order_by(Event.start_date.asc()).all()
    categories = [c.name for c in db.query(EventCategory).order_by(EventCategory.name.asc()).all()]
    result = []
    for e in events:
        content_count = db.query(func.count(ContentRecord.id)).filter_by(event_code=e.event_code).scalar() or 0
        threat_count = db.query(func.count(ContentRecord.id)).filter(ContentRecord.event_code == e.event_code, ContentRecord.risk_score >= 50).scalar() or 0
        result.append({
            "id": e.id,
            "event_code": e.event_code,
            "name": e.name,
            "category_name": e.category_name,
            "start_date": e.start_date,
            "end_date": e.end_date,
            "districts": e.districts or [],
            "official_reference": e.official_reference,
            "associated_fraud_categories": e.associated_fraud_categories or [],
            "historical_observations": e.historical_observations or {},
            "risk_score": e.risk_score,
            "patrol_priority": e.patrol_priority,
            "verification_status": e.verification_status,
            "risk_explanation": e.risk_explanation,
            "content_count": content_count,
            "threat_count": threat_count,
            "is_demo_data": e.is_demo_data,
        })
    return {"events": result, "categories": categories}


@app.post("/api/v1/events")
def create_event(payload: EventUpsertRequest, db: Session = Depends(get_db), user: User = Depends(require_roles("Administrator", "Supervisor", "Analyst"))):
    code = payload.event_code or f"EVT-TN-{uuid.uuid4().hex[:6].upper()}"
    cat = db.query(EventCategory).filter_by(name=payload.category_name).first()
    evt = Event(
        event_code=code,
        name=payload.name,
        category_id=cat.id if cat else None,
        category_name=payload.category_name,
        start_date=payload.start_date,
        end_date=payload.end_date,
        districts=payload.districts,
        official_reference=payload.official_reference,
        associated_fraud_categories=payload.associated_fraud_categories,
        risk_score=payload.risk_score,
        patrol_priority=payload.patrol_priority,
        verification_status=payload.verification_status,
        risk_explanation=payload.risk_explanation or f"Configured {payload.category_name} monitoring window.",
        is_demo_data=False,
    )
    db.add(evt)
    db.commit()
    log_audit(db, user, "event_created", "event", code, {"name": payload.name})
    return {"event_code": code, "id": evt.id}


@app.put("/api/v1/events/{event_code}")
def update_event(event_code: str, payload: EventUpsertRequest, db: Session = Depends(get_db), user: User = Depends(require_roles("Administrator", "Supervisor", "Analyst"))):
    evt = db.query(Event).filter_by(event_code=event_code).first()
    if not evt:
        raise HTTPException(status_code=404, detail="Event not found.")
    evt.name = payload.name
    evt.category_name = payload.category_name
    evt.start_date = payload.start_date
    evt.end_date = payload.end_date
    evt.districts = payload.districts
    evt.official_reference = payload.official_reference
    evt.associated_fraud_categories = payload.associated_fraud_categories
    evt.risk_score = payload.risk_score
    evt.patrol_priority = payload.patrol_priority
    evt.verification_status = payload.verification_status
    evt.risk_explanation = payload.risk_explanation
    db.commit()
    log_audit(db, user, "event_updated", "event", event_code, {"name": payload.name})
    return {"event_code": event_code, "updated": True}


# ------------------------------------------------------------------
# 04. Threat Forecasting
# ------------------------------------------------------------------
@app.get("/api/v1/forecasts")
def get_forecasts(horizon: int = Query(7), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(Forecast).filter_by(horizon_days=horizon).order_by(desc(Forecast.risk_score)).all()
    if not rows:
        rows = db.query(Forecast).order_by(desc(Forecast.risk_score)).all()
    # District aggregated observations
    dist_rows = (
        db.query(ContentRecord.district, func.count(ContentRecord.id), func.avg(ContentRecord.risk_score))
        .group_by(ContentRecord.district)
        .all()
    )
    return {
        "horizon_days": horizon,
        "method_banner": "Rule-Based Risk Assessment Active — Insufficient multi-year historical series for a trained forecasting model.",
        "forecasts": [
            {
                "id": f.id,
                "horizon_days": f.horizon_days,
                "event_code": f.event_code,
                "event_name": f.event_name,
                "district": f.district,
                "risk_score": f.risk_score,
                "risk_level": f.risk_level,
                "method": f.method,
                "confidence": f.confidence,
                "uncertainty_note": f.uncertainty_note,
                "contributing_factors": f.contributing_factors,
                "supporting_observations": f.supporting_observations,
                "recommended_priority": f.recommended_priority,
            }
            for f in rows
        ],
        "district_observations": [
            {"district": d, "observations": cnt, "avg_risk": round(float(avg or 0), 1)}
            for d, cnt, avg in sorted(dist_rows, key=lambda x: x[2] or 0, reverse=True)
        ],
    }


# ------------------------------------------------------------------
# 05. Campaign Intelligence (React Flow graph)
# ------------------------------------------------------------------
@app.get("/api/v1/campaigns")
def list_campaigns(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(Campaign).order_by(desc(Campaign.peak_risk_score)).all()
    return {
        "campaigns": [
            {
                "id": c.id,
                "campaign_code": c.campaign_code,
                "title": c.title,
                "event_code": c.event_code,
                "fraud_category": c.fraud_category,
                "payment_ref_hash": c.payment_ref_hash,
                "languages": c.languages or [],
                "record_count": c.record_count,
                "peak_risk_score": c.peak_risk_score,
                "status": c.status,
                "evolution_summary": c.evolution_summary,
                "first_seen_at": _serialize_dt(c.first_seen_at),
                "last_seen_at": _serialize_dt(c.last_seen_at),
                "is_demo_data": c.is_demo_data,
            }
            for c in rows
        ]
    }


@app.get("/api/v1/campaigns/{campaign_code}/graph")
def get_campaign_graph(campaign_code: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    camp = db.query(Campaign).filter_by(campaign_code=campaign_code).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    rels = db.query(CampaignRelationship).filter_by(campaign_id=camp.id).all()
    nodes_map: dict[str, dict[str, Any]] = {}
    edges = []
    for r in rels:
        nodes_map[r.source_node_id] = {"id": r.source_node_id, "type": r.source_node_type, "label": r.source_label}
        nodes_map[r.target_node_id] = {"id": r.target_node_id, "type": r.target_node_type, "label": r.target_label}
        edges.append({
            "id": f"e-{r.id}",
            "source": r.source_node_id,
            "target": r.target_node_id,
            "relation": r.relation_type,
            "weight": r.weight,
            "explanation": r.explanation,
        })
    variants = (
        db.query(ContentRecord)
        .filter_by(campaign_code=campaign_code)
        .order_by(ContentRecord.observed_at.asc())
        .all()
    )
    return {
        "campaign": {
            "campaign_code": camp.campaign_code,
            "title": camp.title,
            "fraud_category": camp.fraud_category,
            "payment_ref_hash": camp.payment_ref_hash,
            "languages": camp.languages,
            "peak_risk_score": camp.peak_risk_score,
            "evolution_summary": camp.evolution_summary,
        },
        "nodes": list(nodes_map.values()),
        "edges": edges,
        "timeline_variants": [
            {
                "content_id": v.content_id,
                "language_label": v.language_label,
                "district": v.district,
                "timestamp": _serialize_dt(v.observed_at),
                "preview": mask_pii(v.sanitized_text[:220]),
                "risk_score": v.risk_score,
                "risk_level": v.risk_level,
                "verification_status": v.verification_status,
            }
            for v in variants
        ],
    }


# ------------------------------------------------------------------
# 06. Geospatial Intelligence (Tamil Nadu Districts)
# ------------------------------------------------------------------
@app.get("/api/v1/geospatial")
def get_geospatial(category: str = "", db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(ContentRecord)
    if category:
        q = q.filter(ContentRecord.detected_fraud_category == category)
    records = q.all()
    events = db.query(Event).all()
    agg: dict[str, dict[str, Any]] = defaultdict(lambda: {"district": "", "total": 0, "threats": 0, "risk_sum": 0.0, "languages": Counter(), "categories": Counter(), "events": []})
    for r in records:
        d = agg[r.district]
        d["district"] = r.district
        d["total"] += 1
        d["risk_sum"] += r.risk_score
        if r.risk_score >= 50:
            d["threats"] += 1
        d["languages"][r.language_label] += 1
        if r.detected_fraud_category not in ("None", "Unverified"):
            d["categories"][r.detected_fraud_category] += 1
    for e in events:
        for dist in (e.districts or []):
            agg[dist]["district"] = dist
            agg[dist]["events"].append({"event_code": e.event_code, "name": e.name, "priority": e.patrol_priority})
    districts_out = [
        {
            "district": v["district"],
            "total": v["total"],
            "threats": v["threats"],
            "avg_risk": round(v["risk_sum"] / max(1, v["total"]), 1),
            "languages": dict(v["languages"]),
            "top_category": v["categories"].most_common(1)[0][0] if v["categories"] else "None",
            "events": v["events"][:5],
        }
        for v in agg.values()
        if v["district"]
    ]
    return {
        "districts": sorted(districts_out, key=lambda x: x["threats"], reverse=True),
        "is_synthetic_demo_data": True,
        "disclaimer": "Aggregated district observations are synthetic demonstration records and do not represent live law-enforcement intelligence.",
    }


# ------------------------------------------------------------------
# 07. AI Agent Centre + Flagship Demonstration + Reset
# ------------------------------------------------------------------
@app.get("/api/v1/agents")
def list_agents(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    out = []
    for meta in AGENT_REGISTRY:
        execs = (
            db.query(AgentExecution)
            .filter_by(agent_id=meta["agent_id"])
            .order_by(desc(AgentExecution.executed_at))
            .limit(8)
            .all()
        )
        latest = execs[0] if execs else None
        out.append({
            **meta,
            "status": latest.status if latest else "idle",
            "current_task": latest.task if latest else "Standing by",
            "input_summary": latest.input_summary if latest else "",
            "output_summary": latest.output_summary if latest else "",
            "execution_duration_ms": latest.duration_ms if latest else 0.0,
            "last_execution_time": _serialize_dt(latest.executed_at) if latest else None,
            "retry_count": latest.retry_count if latest else 0,
            "evidence_refs": latest.evidence_refs if latest else [],
            "history": [
                {
                    "run_id": e.run_id,
                    "status": e.status,
                    "task": e.task,
                    "duration_ms": e.duration_ms,
                    "output_summary": e.output_summary,
                    "executed_at": _serialize_dt(e.executed_at),
                }
                for e in execs
            ],
        })
    return {"agents": out, "provider": get_provider_status(), "nlp": get_nlp_backend_info()}


@app.post("/api/v1/demo/run")
async def run_flagship_demo(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Supervisor", "Analyst")),
):
    """Execute the complete flagship scenario through the actual LangGraph backend:
    1. Upcoming Pongal Festival recognized by Event Intelligence Agent
    2. Patrol Planning Agent escalates priority inside fixed budget
    3. Three synthetic ads (Tamil, English, Tanglish) requesting ₹99 for a free gift
    4. Multilingual + Campaign + Verification agents correlate & detect discrepancy
    5. Creates Alert, Evidence record, Draft Intelligence Report, Tamil Awareness Draft
    6. Streams every agent execution step via WebSocket
    """
    run_id = f"DEMO-{uuid.uuid4().hex[:6].upper()}"
    evt = db.query(Event).filter_by(event_code="EVT-TN-PONGAL-2027").first()
    notices = _notices_as_dicts(db)
    flagship_items = db.query(ContentRecord).filter_by(campaign_code="CMP-FLAGSHIP-PONGAL99").all()
    items_payload = [
        {
            "content_id": c.content_id,
            "text": c.raw_text,
            "event_code": c.event_code,
            "source_category": c.source_category,
            "payment_ref_hash": c.payment_ref_hash,
            "timestamp": _serialize_dt(c.observed_at),
        }
        for c in flagship_items
    ]
    evt_payload = {
        "event_code": evt.event_code if evt else "EVT-TN-PONGAL-2027",
        "name": evt.name if evt else "Pongal Harvest Festival 2027",
        "category": evt.category_name if evt else "Festivals",
        "districts": evt.districts if evt else ["Chennai", "Madurai", "Coimbatore"],
        "official_ref": evt.official_reference if evt else "DEMO-NOTICE-PONGAL-2027-01",
        "fraud_categories": evt.associated_fraud_categories if evt else ["Fake Gift Offer", "Unauthorized Fee"],
        "risk_prior": evt.risk_score if evt else 86,
        "days_to_event": 3,
    }

    steps_collected: list[dict[str, Any]] = []

    def _on_step(step: dict[str, Any]) -> None:
        steps_collected.append(step)

    result = run_kavalan_graph(
        {
            "run_id": run_id,
            "event": evt_payload,
            "official_notices": notices,
            "items": items_payload,
            "budget": 120,
            "thresholds": _get_thresholds(db),
        },
        on_step=_on_step,
    )

    # Persist every agent execution & broadcast live over WebSocket
    for step in steps_collected:
        db.add(AgentExecution(
            run_id=run_id,
            agent_id=step["agent_id"],
            agent_name=step["agent_name"],
            status=step["status"],
            task=step["task"],
            input_summary=step["input_summary"],
            output_summary=step["output_summary"],
            duration_ms=step["duration_ms"],
            retry_count=step.get("retry_count", 0),
            evidence_refs=step.get("evidence_refs", []),
        ))
        await ws_manager.broadcast("demo_agent_step", {"run_id": run_id, **step})

    # Ensure flagship alert exists & reset to Officer Review for live walkthrough
    alert = db.query(Alert).filter_by(campaign_code="CMP-FLAGSHIP-PONGAL99").first()
    if alert:
        alert.status = "Officer Review"
        alert.assigned_officer = user.full_name
        alert.decision = None
        alert.decision_at = None
        alert_code = alert.alert_code
    else:
        alert_code = f"ALT-DEMO-{uuid.uuid4().hex[:4].upper()}"
        alert = Alert(
            alert_code=alert_code,
            title="Pongal Free Gift ₹99 Disguised Fee Campaign",
            event_code=evt_payload["event_code"],
            campaign_code="CMP-FLAGSHIP-PONGAL99",
            official_notice_ref=evt_payload["official_ref"],
            district="Chennai",
            fraud_category="Fake Gift Offer",
            risk_score=max((x["score"]["risk_score"] for x in result.get("scored_items", [])), default=88.0),
            risk_level="Critical",
            confidence=0.93,
            status="Officer Review",
            assigned_officer=user.full_name,
            summary="Three correlated ads (Tamil, English, Tanglish) request ₹99 for a free festival gift.",
            explanation="Payment request contradicts the in-force official circular confirming ₹0 fee.",
            is_demo_data=True,
            is_flagship=True,
        )
        db.add(alert)

    # Generate fresh demonstration intelligence report PDF
    rpt_code = f"RPT-{run_id}"
    pdf_path = settings.REPORT_DIR / f"{rpt_code}.pdf"
    rpt_data = {
        "report_code": rpt_code,
        "report_type": "Event-specific threat assessment",
        "title": f"Flagship Scenario Report — {evt_payload['name']}",
        "executive_summary": (
            f"Automated 10-agent LangGraph run ({run_id}) detected 3 cross-lingual variants "
            "(Tamil, Tanglish, English) promoting a free festival gift while demanding a fictional ₹99 fee. "
            "Verification against the in-force official notice confirmed a direct payment discrepancy."
        ),
        "key_observations": [
            f"Event recognized: {evt_payload['name']} ({evt_payload['days_to_event']} days away).",
            f"Patrol budget rebalanced to {result['patrol_allocation']['event_priority_slots']}/120 checks for event window.",
            "All 3 variants clustered via privacy-preserving payment reference hash and canonical concept similarity.",
            "Official notice DEMO-NOTICE-PONGAL-2027-01 specifies ₹0 fee (Free).",
        ],
        "evidence_refs": [it["content_id"] for it in items_payload] + [evt_payload["official_ref"]],
        "risk_assessment": "Critical (prototype threshold 75-100). Mandatory authorized officer review triggered.",
        "recommended_actions": [
            "Open alert in Officer Review queue and inspect side-by-side notice comparison.",
            "Approve Tamil/English/Tanglish public awareness draft prior to any external outreach.",
        ],
        "limitations": "Entire workflow uses synthetic demonstration data; zero external messages sent.",
        "approval_status": "Pending Officer Approval",
        "generated_by": user.username,
        "is_demo_data": True,
    }
    generate_intelligence_pdf(rpt_data, pdf_path)
    db.add(Report(
        report_code=rpt_code,
        report_type=rpt_data["report_type"],
        title=rpt_data["title"],
        executive_summary=rpt_data["executive_summary"],
        key_observations=rpt_data["key_observations"],
        evidence_refs=rpt_data["evidence_refs"],
        risk_assessment=rpt_data["risk_assessment"],
        recommended_actions=rpt_data["recommended_actions"],
        limitations=rpt_data["limitations"],
        approval_status=rpt_data["approval_status"],
        pdf_path=str(pdf_path),
        generated_by=user.username,
        is_demo_data=True,
    ))

    db.commit()
    log_audit(db, user, "flagship_demo_executed", "workflow", run_id, {"alert_code": alert_code, "report_code": rpt_code})
    await ws_manager.broadcast("demo_completed", {"run_id": run_id, "alert_code": alert_code, "report_code": rpt_code})

    return {
        "run_id": run_id,
        "route_taken": result.get("route_taken"),
        "patrol_allocation": result.get("patrol_allocation"),
        "alert_code": alert_code,
        "campaign_code": "CMP-FLAGSHIP-PONGAL99",
        "report_code": rpt_code,
        "awareness_draft_code": "AWR-2026-TA-01",
        "scored_items": result.get("scored_items"),
        "steps": steps_collected,
        "human_approval_required": True,
    }


@app.post("/api/v1/demo/reset")
async def reset_demo(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Supervisor", "Analyst")),
):
    """Reset the flagship demonstration state so it can be replayed cleanly."""
    alert = db.query(Alert).filter_by(campaign_code="CMP-FLAGSHIP-PONGAL99").first()
    if alert:
        alert.status = "Officer Review"
        alert.decision = None
        alert.decision_at = None
        alert.assigned_officer = "Unassigned"
    db.query(AwarenessDraft).filter_by(alert_code=alert.alert_code if alert else "ALT-2026-0001").update(
        {"approval_status": "Pending Human Approval", "approved_by": None, "approved_at": None}
    )
    db.query(AgentExecution).filter(AgentExecution.run_id.like("DEMO-%")).delete(synchronize_session=False)
    db.commit()
    log_audit(db, user, "flagship_demo_reset", "workflow", "CMP-FLAGSHIP-PONGAL99")
    await ws_manager.broadcast("demo_reset", {"status": "ready"})
    return {"status": "reset", "message": "Demonstration scenario reset and ready to run again."}


# ------------------------------------------------------------------
# 08. Evidence Management
# ------------------------------------------------------------------
@app.get("/api/v1/evidence")
def list_evidence(search: str = "", db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(EvidenceRecord)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(EvidenceRecord.evidence_code.ilike(like), EvidenceRecord.alert_code.ilike(like), EvidenceRecord.extracted_text.ilike(like)))
    rows = q.order_by(desc(EvidenceRecord.collected_at)).all()
    return {
        "items": [
            {
                "id": ev.id,
                "evidence_code": ev.evidence_code,
                "alert_code": ev.alert_code,
                "content_id": ev.content_id,
                "content_type": ev.content_type,
                "original_filename": ev.original_filename,
                "original_material": mask_pii(ev.original_material),
                "extracted_text": mask_pii(ev.extracted_text),
                "source_reference": ev.source_reference,
                "integrity_hash_sha256": ev.integrity_hash_sha256,
                "verification_results": ev.verification_results,
                "officer_annotations": ev.officer_annotations or [],
                "access_history": ev.access_history or [],
                "version": ev.version,
                "retention_status": ev.retention_status,
                "collected_at": _serialize_dt(ev.collected_at),
                "is_demo_data": ev.is_demo_data,
            }
            for ev in rows
        ]
    }


@app.post("/api/v1/evidence/{evidence_code}/verify-hash")
def verify_evidence_hash(evidence_code: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ev = db.query(EvidenceRecord).filter_by(evidence_code=evidence_code).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence record not found.")
    if ev.stored_path and Path(ev.stored_path).exists():
        current_hash = sha256_integrity(Path(ev.stored_path).read_bytes())
    else:
        current_hash = sha256_integrity(ev.original_material)
    hist = list(ev.access_history or [])
    hist.append({"actor": user.username, "action": "hash_verified", "ts": datetime.now(timezone.utc).isoformat()})
    ev.access_history = hist
    db.commit()
    return {"evidence_code": evidence_code, "stored_hash": ev.integrity_hash_sha256, "computed_hash": current_hash, "intact": current_hash == ev.integrity_hash_sha256}


class AnnotationRequest(BaseModel):
    note: str = Field(min_length=2, max_length=1000)


@app.post("/api/v1/evidence/{evidence_code}/annotate")
def annotate_evidence(evidence_code: str, payload: AnnotationRequest, db: Session = Depends(get_db), user: User = Depends(require_roles("Administrator", "Supervisor", "Analyst"))):
    ev = db.query(EvidenceRecord).filter_by(evidence_code=evidence_code).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence record not found.")
    ann = list(ev.officer_annotations or [])
    ann.append({"author": user.full_name, "note": payload.note, "ts": datetime.now(timezone.utc).isoformat()})
    ev.officer_annotations = ann
    ev.version = (ev.version or 1) + 1
    db.commit()
    log_audit(db, user, "evidence_annotated", "evidence", evidence_code, {"version": ev.version})
    return {"evidence_code": evidence_code, "version": ev.version, "annotations": ann}


# ------------------------------------------------------------------
# 09. Officer Review Workflow (Alerts + Lifecycle + Decisions)
# ------------------------------------------------------------------
class ReviewDecisionRequest(BaseModel):
    decision: str
    # False positive | Insufficient evidence | Confirmed misleading claim | Further investigation required
    comments: str = ""
    escalated_to: str = ""


@app.get("/api/v1/alerts")
def list_alerts(
    status: str = "",
    risk_level: str = "",
    search: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = db.query(Alert)
    if status:
        q = q.filter(Alert.status == status)
    if risk_level:
        q = q.filter(Alert.risk_level == risk_level)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(Alert.alert_code.ilike(like), Alert.title.ilike(like), Alert.district.ilike(like)))
    rows = q.order_by(desc(Alert.is_flagship), desc(Alert.risk_score), desc(Alert.created_at)).all()
    items = []
    for a in rows:
        reviews = db.query(OfficerReview).filter_by(alert_id=a.id).order_by(desc(OfficerReview.created_at)).all()
        notice = db.query(OfficialNotice).filter_by(reference_code=a.official_notice_ref).first() if a.official_notice_ref else None
        ev = db.query(EvidenceRecord).filter_by(alert_code=a.alert_code).first()
        items.append({
            "id": a.id,
            "alert_code": a.alert_code,
            "title": a.title,
            "event_code": a.event_code,
            "campaign_code": a.campaign_code,
            "content_id": a.content_id,
            "official_notice_ref": a.official_notice_ref,
            "official_notice": {
                "reference_code": notice.reference_code,
                "title": notice.title,
                "official_fee": notice.official_fee,
                "official_url": notice.official_url,
                "notice_text": notice.notice_text,
                "effective_from": _serialize_dt(notice.effective_from),
            } if notice else None,
            "evidence_code": ev.evidence_code if ev else None,
            "evidence_text": mask_pii(ev.extracted_text) if ev else "",
            "district": a.district,
            "fraud_category": a.fraud_category,
            "risk_score": a.risk_score,
            "risk_level": a.risk_level,
            "confidence": a.confidence,
            "status": a.status,
            "assigned_officer": a.assigned_officer,
            "summary": a.summary,
            "explanation": a.explanation,
            "discrepancy_summary": a.discrepancy_summary or [],
            "decision": a.decision,
            "decision_at": _serialize_dt(a.decision_at),
            "response_time_minutes": a.response_time_minutes,
            "is_flagship": a.is_flagship,
            "is_demo_data": a.is_demo_data,
            "created_at": _serialize_dt(a.created_at),
            "reviews": [
                {
                    "reviewer_name": r.reviewer_name,
                    "decision": r.decision,
                    "comments": r.comments,
                    "escalated_to": r.escalated_to,
                    "created_at": _serialize_dt(r.created_at),
                }
                for r in reviews
            ],
        })
    return {"alerts": items}


@app.post("/api/v1/alerts/{alert_code}/review")
async def submit_officer_review(
    alert_code: str,
    payload: ReviewDecisionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Supervisor", "Analyst")),
):
    valid = {
        "False positive",
        "Insufficient evidence",
        "Confirmed misleading claim",
        "Further investigation required",
    }
    if payload.decision not in valid:
        raise HTTPException(status_code=400, detail=f"Decision must be one of: {', '.join(sorted(valid))}")

    alert = db.query(Alert).filter_by(alert_code=alert_code).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")

    now = datetime.now(timezone.utc)
    alert.decision = payload.decision
    alert.decision_at = now
    alert.assigned_officer = payload.escalated_to or user.full_name
    alert.status = (
        "Dismissed" if payload.decision == "False positive"
        else "AI Verification" if payload.decision == "Insufficient evidence"
        else "Officer Review" if payload.decision == "Further investigation required"
        else "Resolved"
    )
    if alert.created_at:
        created = alert.created_at.replace(tzinfo=timezone.utc) if alert.created_at.tzinfo is None else alert.created_at
        alert.response_time_minutes = round(max(1.2, min(180.0, (now - created).total_seconds() / 60.0)), 1)

    review = OfficerReview(
        alert_id=alert.id,
        alert_code=alert.alert_code,
        reviewer_username=user.username,
        reviewer_name=user.full_name,
        decision=payload.decision,
        comments=payload.comments,
        escalated_to=payload.escalated_to,
    )
    db.add(review)
    db.add(Feedback(
        alert_code=alert.alert_code,
        event_code=alert.event_code,
        decision=payload.decision,
        is_false_positive=(payload.decision == "False positive"),
        recommended_adjustment=(
            "Lower priority weight for matching benign template."
            if payload.decision == "False positive"
            else "Maintain heightened event-window patrol interval."
            if payload.decision == "Confirmed misleading claim"
            else "Schedule follow-up notice check."
        ),
        applied=False,
        submitted_by=user.username,
    ))
    db.commit()
    log_audit(db, user, "officer_review_decision", "alert", alert_code, {"decision": payload.decision, "comments": payload.comments})
    await ws_manager.broadcast("officer_decision", {"alert_code": alert_code, "decision": payload.decision, "status": alert.status})
    return {"alert_code": alert_code, "status": alert.status, "decision": payload.decision}


# ------------------------------------------------------------------
# 10. Evaluation Harness (Mode A Fixed vs Mode B Event-Aware Adaptive)
# ------------------------------------------------------------------
@app.get("/api/v1/evaluation/run")
def run_evaluation(
    budget: int = Query(120, ge=30, le=300),
    threshold: float = Query(50.0, ge=20.0, le=90.0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ds_file = settings.DATASET_DIR / "synthetic_records_300.json"
    records = json.loads(ds_file.read_text(encoding="utf-8")) if ds_file.exists() else generate_dataset(settings.DATASET_DIR)
    events_map = {e["event_code"]: e for e in EVENTS_CATALOG}
    notices = _notices_as_dicts(db)
    return run_patrol_evaluation(records, events_map, notices, check_budget=budget, alert_threshold=threshold)


# ------------------------------------------------------------------
# 11. Intelligence Reports (Real PDF Download)
# ------------------------------------------------------------------
class GenerateReportRequest(BaseModel):
    report_type: str = "Daily intelligence briefing"
    title: str = ""
    event_code: Optional[str] = None


@app.get("/api/v1/reports")
def list_reports(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(Report).order_by(desc(Report.created_at)).all()
    return {
        "reports": [
            {
                "report_code": r.report_code,
                "report_type": r.report_type,
                "title": r.title,
                "executive_summary": r.executive_summary,
                "key_observations": r.key_observations or [],
                "evidence_refs": r.evidence_refs or [],
                "risk_assessment": r.risk_assessment,
                "recommended_actions": r.recommended_actions or [],
                "limitations": r.limitations,
                "approval_status": r.approval_status,
                "approved_by": r.approved_by,
                "generated_by": r.generated_by,
                "created_at": _serialize_dt(r.created_at),
                "has_pdf": bool(r.pdf_path and Path(r.pdf_path).exists()),
            }
            for r in rows
        ]
    }


@app.post("/api/v1/reports/generate")
def generate_report(
    payload: GenerateReportRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Supervisor", "Analyst")),
):
    total_cnt = db.query(func.count(ContentRecord.id)).scalar() or 0
    threats = db.query(func.count(ContentRecord.id)).filter(ContentRecord.risk_score >= 50).scalar() or 0
    pending = db.query(func.count(Alert.id)).filter(Alert.status.in_(["New Alert", "Officer Review"])).scalar() or 0
    ev_refs = [r[0] for r in db.query(EvidenceRecord.evidence_code).limit(10).all()]

    code = f"RPT-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    title = payload.title.strip() or f"{payload.report_type} — {datetime.now(timezone.utc).strftime('%Y-%m-%d')}"
    data = {
        "report_code": code,
        "report_type": payload.report_type,
        "title": title,
        "executive_summary": (
            f"Compiled live from {total_cnt} stored records. Identified {threats} record(s) scoring ≥50 (High/Critical prototype band) "
            f"with {pending} alert(s) currently pending authorized officer review."
        ),
        "key_observations": [
            f"Total content analysed: {total_cnt}",
            f"High/Critical risk-scored items: {threats}",
            f"Pending officer reviews: {pending}",
            "All external communications remain blocked pending explicit human approval.",
        ],
        "evidence_refs": ev_refs,
        "risk_assessment": "Prototype scoring bands (0-24 Low, 25-49 Moderate, 50-74 High, 75-100 Critical) active.",
        "recommended_actions": [
            "Prioritize pending officer review queue items linked to imminent events.",
            "Validate draft awareness advisories prior to public distribution.",
        ],
        "limitations": "Includes synthetic demonstration records. Verify all findings against official primary circulars.",
        "approval_status": "Pending Officer Approval",
        "generated_by": user.username,
        "is_demo_data": True,
    }
    pdf_path = settings.REPORT_DIR / f"{code}.pdf"
    generate_intelligence_pdf(data, pdf_path)
    db.add(Report(**data, pdf_path=str(pdf_path)))
    db.commit()
    log_audit(db, user, "report_generated", "report", code, {"type": payload.report_type})
    return {"report_code": code, "title": title, "pdf_url": f"/api/v1/reports/{code}/pdf"}


@app.get("/api/v1/reports/{report_code}/pdf")
def download_report_pdf(report_code: str, db: Session = Depends(get_db)):
    rpt = db.query(Report).filter_by(report_code=report_code).first()
    if not rpt or not rpt.pdf_path or not Path(rpt.pdf_path).exists():
        raise HTTPException(status_code=404, detail="PDF report not found.")
    return FileResponse(rpt.pdf_path, media_type="application/pdf", filename=f"{report_code}.pdf")


# ------------------------------------------------------------------
# 12. Public Awareness Generator (Mandatory Human Approval)
# ------------------------------------------------------------------
class CreateAwarenessRequest(BaseModel):
    event_code: str = "EVT-TN-PONGAL-2027"
    language: str = "ta"  # ta | en | ta-en
    alert_code: Optional[str] = None
    custom_topic: str = ""


class ApproveAwarenessRequest(BaseModel):
    status: str  # Approved for Outreach | Rejected


@app.get("/api/v1/awareness")
def list_awareness(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(AwarenessDraft).order_by(desc(AwarenessDraft.created_at)).all()
    return {
        "drafts": [
            {
                "draft_code": d.draft_code,
                "alert_code": d.alert_code,
                "event_code": d.event_code,
                "language": d.language,
                "language_label": d.language_label,
                "title": d.title,
                "short_warning": d.short_warning,
                "detailed_advisory": d.detailed_advisory,
                "social_media_draft": d.social_media_draft,
                "sms_warning": d.sms_warning,
                "printable_text": d.printable_text,
                "approval_status": d.approval_status,
                "approved_by": d.approved_by,
                "approved_at": _serialize_dt(d.approved_at),
                "created_at": _serialize_dt(d.created_at),
            }
            for d in rows
        ]
    }


@app.post("/api/v1/awareness/generate")
def generate_awareness(
    payload: CreateAwarenessRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Supervisor", "Analyst")),
):
    evt = db.query(Event).filter_by(event_code=payload.event_code).first()
    evt_name = evt.name if evt else payload.custom_topic or "Public Event"
    lang_map = {"ta": "Tamil", "en": "English", "ta-en": "Tanglish"}
    label = lang_map.get(payload.language, "English")
    code = f"AWR-{payload.language.upper()}-{uuid.uuid4().hex[:5].upper()}"
    topic = payload.custom_topic.strip() or evt_name

    if payload.language == "ta":
        title = f"{topic} — பொது எச்சரிக்கை வரைவு"
        short_w = f"{topic} பெயரில் கோரப்படும் சரிபார்க்கப்படாத கட்டண இணைப்புகளை நம்ப வேண்டாம்."
        detail = f"அதிகாரப்பூர்வ அறிவிப்பை சரிபார்க்காமல் {topic} தொடர்பான எந்தவொரு பணப் பரிமாற்றமும் செய்ய வேண்டாம். சந்தேகத்திற்கிடமான இணைப்புகள் மற்றும் செய்திகளை உடனடியாக புகாரளிக்கவும்."
        sms = f"எச்சரிக்கை: {topic} பெயரில் பணம் கோரும் தெரியாத இணைப்புகளில் செலுத்த வேண்டாம். அதிகாரப்பூர்வ தளத்தில் சரிபார்க்கவும்."
    elif payload.language == "ta-en":
        title = f"{topic} — Public Warning Draft"
        short_w = f"{topic} perla varra unverified payment links-la money send pannadheenga."
        detail = f"Official notice verify pannama {topic} ku entha registration fee-um pay panna vendam. Unknown UPI/links avoid pannunga."
        sms = f"Alert: {topic} unverified fee links avoid pannunga. Official portal la confirm pannunga."
    else:
        title = f"{topic} — Public Awareness Draft"
        short_w = f"Verify official notices before paying any fee advertised under {topic}."
        detail = f"Multiple circulating claims related to {topic} may include unauthorized payment requests. Confirm fee schedules exclusively via official portals before transferring funds."
        sms = f"ALERT: Verify official notices before paying fees for {topic}. Avoid unknown payment links."

    draft = AwarenessDraft(
        draft_code=code,
        alert_code=payload.alert_code,
        event_code=payload.event_code,
        language=payload.language,
        language_label=label,
        title=title,
        short_warning=short_w,
        detailed_advisory=detail,
        social_media_draft=f"[DRAFT - PENDING APPROVAL] {short_w}",
        sms_warning=sms[:160],
        printable_text=f"{title}\n\n{short_w}\n\n{detail}\n\nSMS: {sms[:160]}",
        approval_status="Pending Human Approval",
        is_demo_data=False,
    )
    db.add(draft)
    db.commit()
    log_audit(db, user, "awareness_draft_created", "awareness_draft", code, {"language": payload.language})
    return {"draft_code": code, "approval_status": draft.approval_status}


@app.post("/api/v1/awareness/{draft_code}/approval")
def approve_awareness(
    draft_code: str,
    payload: ApproveAwarenessRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Supervisor")),
):
    if payload.status not in ("Approved for Outreach", "Rejected"):
        raise HTTPException(status_code=400, detail="Status must be 'Approved for Outreach' or 'Rejected'.")
    draft = db.query(AwarenessDraft).filter_by(draft_code=draft_code).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Awareness draft not found.")
    draft.approval_status = payload.status
    draft.approved_by = user.username
    draft.approved_at = datetime.now(timezone.utc)
    db.commit()
    log_audit(db, user, "awareness_approval", "awareness_draft", draft_code, {"status": payload.status})
    return {"draft_code": draft_code, "approval_status": draft.approval_status, "approved_by": user.username}


# ------------------------------------------------------------------
# 13. AI Intelligence Copilot (RAG grounded in stored records)
# ------------------------------------------------------------------
class CopilotQueryRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1200)


@app.post("/api/v1/copilot/ask")
async def copilot_ask(payload: CopilotQueryRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q_lower = payload.question.lower()
    events = db.query(Event).order_by(desc(Event.risk_score)).limit(5).all()
    alerts = db.query(Alert).order_by(desc(Alert.risk_score)).limit(5).all()
    total_cnt = db.query(func.count(ContentRecord.id)).scalar() or 0
    threats_cnt = db.query(func.count(ContentRecord.id)).filter(ContentRecord.risk_score >= 50).scalar() or 0
    campaigns = db.query(Campaign).order_by(desc(Campaign.peak_risk_score)).limit(4).all()
    notices = db.query(OfficialNotice).limit(5).all()

    citations = [e.event_code for e in events[:3]] + [a.alert_code for a in alerts[:3]] + [n.reference_code for n in notices[:2]]
    facts = (
        f"Total records: {total_cnt}. High/Critical scored (>=50): {threats_cnt}.\n"
        f"Top Events: " + "; ".join(f"{e.event_code} {e.name} (risk {e.risk_score:.0f}, priority {e.patrol_priority})" for e in events) + "\n"
        f"Top Alerts: " + "; ".join(f"{a.alert_code} {a.title} (score {a.risk_score:.1f}, status {a.status})" for a in alerts) + "\n"
        f"Top Campaigns: " + "; ".join(f"{c.campaign_code} {c.title} ({', '.join(c.languages or [])})" for c in campaigns)
    )

    llm_out = await generate_grounded_summary(payload.question, facts)
    if llm_out["text"]:
        answer = llm_out["text"]
    else:
        if "event" in q_lower or "week" in q_lower or "monitor" in q_lower:
            lines = [f"Based on stored risk priors, these events require elevated monitoring:"]
            for e in events[:4]:
                lines.append(f"- {e.name} ({e.event_code}): risk {e.risk_score:.0f}/100, priority {e.patrol_priority}, ref {e.official_reference}.")
            answer = "\n".join(lines)
        elif "tamil" in q_lower or "awareness" in q_lower or "notice" in q_lower or "draft" in q_lower:
            draft = db.query(AwarenessDraft).filter_by(language="ta").first()
            answer = (
                f"Prepared Tamil awareness draft ({draft.draft_code if draft else 'AWR-TA'} — Pending Human Approval):\n"
                f"{draft.short_warning if draft else 'இலவச பொங்கல் பரிசுக்காக ₹99 கட்டணம் செலுத்த வேண்டாம்.'}\n\n"
                f"{draft.detailed_advisory if draft else ''}\n\nNote: Requires explicit officer approval before any external outreach."
            )
        elif "campaign" in q_lower or "relationship" in q_lower or "pongal" in q_lower:
            c = campaigns[0] if campaigns else None
            answer = (
                f"Highest-risk campaign cluster is {c.title} ({c.campaign_code}) spanning languages {', '.join(c.languages or [])} "
                f"with {c.record_count} correlated record(s), peak risk {c.peak_risk_score:.1f}/100, and anonymized payment hash "
                f"{c.payment_ref_hash or 'N/A'}. Verified against official notice {notices[0].reference_code if notices else 'N/A'}."
                if c else "No active campaign records are currently available."
            )
        elif "summary" in q_lower or "today" in q_lower or "brief" in q_lower:
            answer = (
                f"Operational Summary (Stored Synthetic Demo Records):\n"
                f"- Total content analysed: {total_cnt}\n"
                f"- Records scoring ≥50 (High/Critical prototype band): {threats_cnt}\n"
                f"- Top alert: {alerts[0].alert_code} — {alerts[0].title} ({alerts[0].risk_score:.1f}/100, {alerts[0].status})\n"
                f"- Active patrol state: {PATROL_STATE['status']}."
            )
        elif "fraud" in q_lower or "category" in q_lower or "increas" in q_lower:
            cats = Counter(c.detected_fraud_category for c in db.query(ContentRecord).filter(ContentRecord.risk_score >= 50).all())
            top = ", ".join(f"{k} ({v})" for k, v in cats.most_common(5)) or "None recorded"
            answer = f"Most frequent risk-flagged fraud categories in stored records: {top}. Figures reflect synthetic demonstration data."
        else:
            answer = (
                f"Grounded summary from {total_cnt} stored records ({threats_cnt} scoring ≥50): "
                f"Top priority event is {events[0].name if events else 'N/A'} ({events[0].event_code if events else ''}); "
                f"highest-priority alert is {alerts[0].alert_code if alerts else 'N/A'}. "
                "Ask specifically about events, categories, campaigns, high-risk explanations, or Tamil awareness drafts."
            )

    log_audit(db, user, "copilot_query", "copilot", "rag", {"question": payload.question[:120]})
    return {
        "question": payload.question,
        "answer": answer,
        "citations": citations,
        "provider": llm_out["provider"],
        "grounded_on_records": total_cnt,
        "disclaimer": "Responses cite stored internal records only (currently synthetic demonstration dataset) and do not constitute final official findings.",
    }


# ------------------------------------------------------------------
# 14. System Settings & Users
# ------------------------------------------------------------------
class SettingUpdateRequest(BaseModel):
    value: dict[str, Any]


@app.get("/api/v1/settings")
def get_settings(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(SystemSetting).all()
    users = db.query(User).all()
    return {
        "settings": {r.key: {"value": r.value, "description": r.description, "updated_by": r.updated_by, "updated_at": _serialize_dt(r.updated_at)} for r in rows},
        "ai_provider_status": get_provider_status(),
        "ocr_status": get_ocr_status(),
        "nlp_status": get_nlp_backend_info(),
        "users": [
            {
                "username": u.username,
                "full_name": u.full_name,
                "email": u.email,
                "badge_code": u.badge_code,
                "role": u.role.name if u.role else "Read-only",
                "mfa_enabled": u.mfa_enabled,
                "is_active": u.is_active,
                "last_login_at": _serialize_dt(u.last_login_at),
            }
            for u in users
        ],
    }


@app.put("/api/v1/settings/{key}")
def update_setting(
    key: str,
    payload: SettingUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Supervisor")),
):
    st = db.query(SystemSetting).filter_by(key=key).first()
    if not st:
        st = SystemSetting(key=key, value=payload.value, updated_by=user.username)
        db.add(st)
    else:
        st.value = payload.value
        st.updated_by = user.username
    db.commit()
    log_audit(db, user, "setting_updated", "system_setting", key, payload.value)
    return {"key": key, "value": st.value}


# ------------------------------------------------------------------
# 15. Audit Logs
# ------------------------------------------------------------------
@app.get("/api/v1/audit-logs")
def list_audit_logs(
    action: str = "",
    actor: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(40, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action.ilike(f"%{action}%"))
    if actor:
        q = q.filter(AuditLog.actor_username.ilike(f"%{actor}%"))
    total = q.count()
    rows = q.order_by(desc(AuditLog.created_at)).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": r.id,
                "actor_username": r.actor_username,
                "actor_role": r.actor_role,
                "action": r.action,
                "resource_type": r.resource_type,
                "resource_id": r.resource_id,
                "status": r.status,
                "ip_address": r.ip_address,
                "details": r.details or {},
                "created_at": _serialize_dt(r.created_at),
            }
            for r in rows
        ],
    }


# ------------------------------------------------------------------
# Production Static SPA Serving (when built frontend is present)
# ------------------------------------------------------------------
_STATIC_DIR = ROOT / "static"
if _STATIC_DIR.exists():
    _assets_dir = _STATIC_DIR / "assets"
    if _assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith(("api/", "ws/", "docs", "redoc", "openapi.json")):
            raise HTTPException(status_code=404, detail="Endpoint not found.")
        candidate = (_STATIC_DIR / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(_STATIC_DIR.resolve())):
            return FileResponse(str(candidate))
        index_file = _STATIC_DIR / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        raise HTTPException(status_code=404, detail="Frontend build not found.")
