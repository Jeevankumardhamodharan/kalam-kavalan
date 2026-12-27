"""Idempotent database initialization and reproducible seed loader."""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from datasets.generate_dataset import EVENTS_CATALOG, generate_dataset
from ml.multilingual import extract_claims
from ml.scoring import (
    detect_anomalies_isolation_forest,
    score_content,
    select_effective_notice,
    verify_claim_against_notice,
)

from .config import settings
from .database import Base, SessionLocal, engine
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
    Permission,
    Report,
    Role,
    SystemSetting,
    ThreatAssessment,
    User,
)
from .pdf_generator import generate_intelligence_pdf
from .security import hash_password, sha256_integrity

ROLE_SPECS = {
    "Administrator": {
        "desc": "Full platform administration, settings, RBAC, and audit oversight.",
        "perms": ["read:all", "write:events", "control:patrol", "review:alerts", "approve:awareness", "manage:settings", "manage:users", "export:redacted", "run:demo"],
    },
    "Supervisor": {
        "desc": "Authorized officer supervisor who reviews alerts, approves advisories, and overrides patrol plans.",
        "perms": ["read:all", "write:events", "control:patrol", "review:alerts", "approve:awareness", "export:redacted", "run:demo"],
    },
    "Analyst": {
        "desc": "Cyber intelligence analyst managing feeds, campaigns, evidence, and reports.",
        "perms": ["read:all", "write:events", "control:patrol", "review:alerts", "export:redacted", "run:demo"],
    },
    "Read-only": {
        "desc": "Read-only observer access to aggregated dashboards and approved briefings.",
        "perms": ["read:all"],
    },
}

DEFAULT_USERS = [
    ("admin", "admin@kalamkavalan.local", "Operations Administrator", "KK-ADM-01", "Admin@2026!", "Administrator"),
    ("supervisor", "supervisor@kalamkavalan.local", "Duty Officer Supervisor", "KK-SUP-12", "Super@2026!", "Supervisor"),
    ("analyst", "analyst@kalamkavalan.local", "Senior Cyber Analyst", "KK-ANL-24", "Analyst@2026!", "Analyst"),
    ("viewer", "viewer@kalamkavalan.local", "Audit Observer", "KK-OBS-08", "Viewer@2026!", "Read-only"),
]

EVENT_CATEGORIES = [
    ("Festivals", "festivals", 1.25, "Major cultural and seasonal festivals with high gift/offer impersonation risk."),
    ("Government welfare announcements", "welfare", 1.2, "Public benefit disbursements, subsidies, and ration announcements."),
    ("Educational admissions", "admissions", 1.1, "College counselling, scholarship, and seat allotment windows."),
    ("Recruitment examinations", "recruitment", 1.1, "Public sector exam notifications, hall tickets, and fee deadlines."),
    ("Sporting events", "sports", 0.9, "Tournaments, stadium passes, and ticketing announcements."),
    ("Public celebrations", "celebrations", 1.0, "Pilgrimages, fairs, and regional mass gatherings."),
    ("Natural disasters", "disasters", 1.35, "Floods, cyclones, and emergency relief fund communications."),
    ("Tourism seasons", "tourism", 0.95, "Peak holiday travel bookings, passes, and accommodations."),
    ("Financial deadlines", "financial", 1.15, "Tax filings, utility renewals, and statutory payment windows."),
    ("Emergency situations", "emergency", 1.35, "Time-sensitive public safety and assistance advisories."),
]


def seed_database(force_reset: bool = False) -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # 1. Roles & Permissions
        perm_map: dict[str, Permission] = {}
        for pcode in sorted({p for s in ROLE_SPECS.values() for p in s["perms"]}):
            obj = db.query(Permission).filter_by(code=pcode).first()
            if not obj:
                obj = Permission(code=pcode, description=f"Permission: {pcode}")
                db.add(obj)
                db.flush()
            perm_map[pcode] = obj

        role_map: dict[str, Role] = {}
        for rname, spec in ROLE_SPECS.items():
            role = db.query(Role).filter_by(name=rname).first()
            if not role:
                role = Role(name=rname, description=spec["desc"])
                role.permissions = [perm_map[p] for p in spec["perms"]]
                db.add(role)
                db.flush()
            role_map[rname] = role

        # 2. Users
        for uname, email, fname, badge, pwd, rname in DEFAULT_USERS:
            if not db.query(User).filter_by(username=uname).first():
                db.add(User(
                    username=uname,
                    email=email,
                    full_name=fname,
                    badge_code=badge,
                    hashed_password=hash_password(pwd),
                    role_id=role_map[rname].id,
                    is_active=True,
                ))
        db.commit()

        # Skip heavy seeding if already populated
        if not force_reset and db.query(ContentRecord).count() >= 250:
            return

        # 3. System Settings
        default_settings = {
            "risk_thresholds": {"moderate": 25, "high": 50, "critical": 75, "prototype_label": True},
            "patrol_config": {"default_check_budget": settings.DEFAULT_CHECK_BUDGET, "baseline_reserve_pct": 20, "mode": "Adaptive"},
            "retention_policy": {"evidence_days": settings.DATA_RETENTION_DAYS, "auto_mask_pii": True, "redacted_exports": True},
            "ai_config": {"provider": "local", "gemini_model": "gemini-2.5-flash", "ollama_model": "qwen2.5:7b", "enable_transformers": False},
            "notifications": {"high_risk_alerts": True, "unverified_digest": True, "source_outage_alert": True},
        }
        for k, v in default_settings.items():
            if not db.query(SystemSetting).filter_by(key=k).first():
                db.add(SystemSetting(key=k, value=v, description=f"Configuration for {k}", updated_by="system"))

        # 4. Event Categories
        cat_map: dict[str, EventCategory] = {}
        for name, slug, weight, desc in EVENT_CATEGORIES:
            ec = db.query(EventCategory).filter_by(name=name).first()
            if not ec:
                ec = EventCategory(name=name, slug=slug, default_risk_weight=weight, description=desc)
                db.add(ec)
                db.flush()
            cat_map[name] = ec

        # 5. Events & Official Notices
        notices_dicts: list[dict] = []
        events_by_code: dict[str, dict] = {}
        for evt in EVENTS_CATALOG:
            events_by_code[evt["event_code"]] = evt
            existing_evt = db.query(Event).filter_by(event_code=evt["event_code"]).first()
            if not existing_evt:
                prio = "Critical" if evt["risk_prior"] >= 85 else ("High" if evt["risk_prior"] >= 70 else ("Medium" if evt["risk_prior"] >= 55 else "Low"))
                db.add(Event(
                    event_code=evt["event_code"],
                    name=evt["name"],
                    category_id=cat_map.get(evt["category"]).id if evt["category"] in cat_map else None,
                    category_name=evt["category"],
                    start_date=evt["start_date"],
                    end_date=evt["end_date"],
                    districts=evt["districts"],
                    official_reference=evt["official_ref"],
                    associated_fraud_categories=evt["fraud_categories"],
                    historical_observations={
                        "prior_year_alerts": max(4, int(evt["risk_prior"] * 0.42)),
                        "common_fee_lures": [99, 149, 199] if evt["official_fee"] == 0 else [evt["official_fee"] + 150],
                        "dominant_language": "Tamil / Tanglish",
                    },
                    risk_score=float(evt["risk_prior"]),
                    patrol_priority=prio,
                    verification_status="Verified",
                    risk_explanation=(
                        f"Risk prior {evt['risk_prior']}/100 based on {evt['category']} window proximity "
                        f"({evt['days_to_event']}d) and historical impersonation frequency."
                    ),
                    is_demo_data=True,
                ))

            eff_dt = datetime(2026, 12, 15, 0, 0, 0, tzinfo=timezone.utc)
            n_ref = evt["official_ref"]
            notice_text = (
                f"Official synthetic demonstration circular {n_ref}: {evt['name']} — {evt['scheme_name']}. "
                f"Prescribed official fee is ₹{evt['official_fee']}"
                f"{' (completely free of charge)' if evt['official_fee'] == 0 else ''}. "
                f"Citizens should rely exclusively on {evt['official_url']}."
            )
            if not db.query(OfficialNotice).filter_by(reference_code=n_ref).first():
                db.add(OfficialNotice(
                    reference_code=n_ref,
                    event_code=evt["event_code"],
                    title=f"{evt['scheme_name']} — Official Fee Notice",
                    issuing_authority="State Public Information Feed (Synthetic Demo)",
                    official_fee=evt["official_fee"],
                    eligibility_summary=f"Eligible participants under {evt['name']} guidelines.",
                    deadline_date=evt["end_date"],
                    official_url=evt["official_url"],
                    notice_text=notice_text,
                    effective_from=eff_dt,
                    version=1,
                    is_demo_data=True,
                ))
            notices_dicts.append({
                "reference_code": n_ref,
                "event_code": evt["event_code"],
                "title": f"{evt['scheme_name']} — Official Fee Notice",
                "official_fee": evt["official_fee"],
                "official_url": evt["official_url"],
                "effective_from": eff_dt.isoformat(),
            })

            # Revised fee notice (date-effective!) for Educational Admissions
            if evt.get("revised_fee") is not None:
                r_ref = f"{n_ref}-R2"
                r_eff = datetime.fromisoformat(evt["revised_effective"])
                if not db.query(OfficialNotice).filter_by(reference_code=r_ref).first():
                    db.add(OfficialNotice(
                        reference_code=r_ref,
                        event_code=evt["event_code"],
                        title=f"{evt['scheme_name']} — Revised Fee Circular (v2)",
                        issuing_authority="State Public Information Feed (Synthetic Demo)",
                        official_fee=evt["revised_fee"],
                        eligibility_summary="Updated statutory counselling fee schedule.",
                        deadline_date=evt["end_date"],
                        official_url=evt["official_url"],
                        notice_text=f"Revised circular {r_ref}: Fee updated from ₹{evt['official_fee']} to ₹{evt['revised_fee']} effective {evt['revised_effective']}.",
                        effective_from=r_eff,
                        version=2,
                        is_demo_data=True,
                    ))
                notices_dicts.append({
                    "reference_code": r_ref,
                    "event_code": evt["event_code"],
                    "title": f"{evt['scheme_name']} — Revised Fee Circular (v2)",
                    "official_fee": evt["revised_fee"],
                    "official_url": evt["official_url"],
                    "effective_from": r_eff.isoformat(),
                })

        db.commit()

        # 6. Authorized Data Sources
        now = datetime.now(timezone.utc)
        sources = [
            ("SRC-OFFICIAL-ADV", "Official Advisory Index", "Official Advisory Feed", "Online", 0.98, 15, 48),
            ("SRC-PUB-FEED", "Approved Public Information Feed", "Approved Public Feed", "Online", 0.82, 30, 86),
            ("SRC-OCR-DROP", "Authorized Poster/Screenshot Intake", "Uploaded Screenshot OCR", "Online", 0.72, 45, 41),
            ("SRC-PDF-PORTAL", "Document & Circular Archive", "Uploaded PDF Notice", "Online", 0.86, 60, 39),
            ("SRC-CITIZEN-SUB", "Public Scam Message Submissions", "Submitted Scam Message", "Online", 0.65, 20, 52),
            ("SRC-DEMO-STREAM", "Synthetic Demonstration Stream", "Synthetic Demo Stream", "Degraded", 0.70, 60, 34),
        ]
        for scode, sname, stype, avail, trust, interval, count in sources:
            if not db.query(DataSource).filter_by(source_code=scode).first():
                db.add(DataSource(
                    source_code=scode,
                    name=sname,
                    source_type=stype,
                    authorization_status="Authorized",
                    availability_status=avail,
                    trust_score=trust,
                    poll_interval_min=interval,
                    last_successful_check=now - timedelta(minutes=8 if avail == "Online" else 47),
                    records_ingested=count,
                    error_message="Simulated intermittent feed latency — automatic retry scheduled." if avail == "Degraded" else "",
                    is_active=True,
                ))
        db.commit()

        # 7. Load or generate 300 reproducible synthetic records
        ds_file = settings.DATASET_DIR / "synthetic_records_300.json"
        if ds_file.exists():
            raw_records = json.loads(ds_file.read_text(encoding="utf-8"))
        else:
            raw_records = generate_dataset(settings.DATASET_DIR)

        # Pass 1: Extract claims & cluster sizes
        pay_hash_counts: dict[str, int] = defaultdict(int)
        extracted_cache: list[dict] = []
        for r in raw_records:
            ext = extract_claims(r["text"], official_ref_hint=r.get("official_ref") or "")
            if not ext["payment_ref_hash"] and r.get("payment_ref_hash"):
                ext["payment_ref_hash"] = r["payment_ref_hash"]
            if ext["payment_ref_hash"]:
                pay_hash_counts[ext["payment_ref_hash"]] += 1
            extracted_cache.append(ext)

        # Pass 2: Score & run IsolationForest anomaly detection
        feat_matrix: list[list[float]] = []
        scored_cache: list[tuple[dict, dict]] = []
        for r, ext in zip(raw_records, extracted_cache):
            evt = events_by_code.get(r["event_code"], {})
            notice = select_effective_notice(notices_dicts, r["event_code"], r["timestamp"])
            if not r.get("has_matching_notice", True):
                notice = None
            ver = verify_claim_against_notice(ext, notice)
            csz = max(1, pay_hash_counts.get(ext["payment_ref_hash"], 1)) if ext["payment_ref_hash"] else 1
            sc = score_content(
                extracted=ext,
                verification=ver,
                event_risk_prior=float(evt.get("risk_prior", 55)),
                days_to_event=int(evt.get("days_to_event", 14)),
                cluster_size=csz,
                source_category=r["source_category"],
                historical_pattern_score=3.5 if ver.get("fee_discrepancy") else 1.0,
            )
            scored_cache.append((ver, sc))
            feat_matrix.append([
                float(ext.get("claimed_fee") or 0),
                1.0 if ver.get("fee_discrepancy") else 0.0,
                float(csz),
                float(len(ext.get("urgency_hits") or [])),
                float(sc["risk_score"]),
            ])

        anomalies = detect_anomalies_isolation_forest(feat_matrix, contamination=0.14)

        campaign_buckets: dict[str, list[tuple[dict, dict, dict, dict]]] = defaultdict(list)

        for r, ext, (ver, sc), anom in zip(raw_records, extracted_cache, scored_cache, anomalies):
            if db.query(ContentRecord).filter_by(content_id=r["content_id"]).first():
                continue
            obs_dt = datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00"))
            cr = ContentRecord(
                content_id=r["content_id"],
                source_category=r["source_category"],
                event_code=r["event_code"],
                event_name=r["event_name"],
                language=r["language"],
                language_label=r["language_label"],
                district=r["district"],
                raw_text=r["text"],
                sanitized_text=ext["sanitized_text"],
                injection_detected=ext["injection_detected"],
                payment_url_masked=r.get("payment_url_masked") or ext["payment_url_masked"],
                payment_ref_hash=ext["payment_ref_hash"],
                detected_fraud_category=r["fraud_category"] if sc["risk_score"] >= 50 else ("Unverified" if not ver["has_notice"] else "None"),
                risk_score=sc["risk_score"],
                risk_level=sc["risk_level"],
                confidence=sc["confidence"],
                verification_status=ver["status"],
                assigned_agent="AGT-07" if ver["fee_discrepancy"] else "AGT-05",
                campaign_code=r["campaign_group_id"],
                ground_truth_label=r["ground_truth_label"],
                variant_type=r["variant_type"],
                is_demo_data=True,
                is_flagship=bool(r.get("is_flagship")),
                evidence_available=sc["risk_score"] >= 50 or bool(r.get("is_flagship")),
                observed_at=obs_dt,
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
                anomaly_score=anom["anomaly_score"],
                is_anomaly=anom["is_anomaly"],
                official_notice_ref=ver.get("official_ref"),
                shap_method=sc["shap_method"],
                prototype_notice=sc["prototype_thresholds_note"],
                assessed_at=obs_dt,
            ))

            if r["campaign_group_id"].startswith("CMP-SYN-") or r["campaign_group_id"] == "CMP-FLAGSHIP-PONGAL99":
                campaign_buckets[r["campaign_group_id"]].append((r, ext, ver, sc))

        db.commit()

        # 8. Build Campaigns, Relationships, Evidence Records, and Alerts
        alert_seq = 1
        ev_seq = 1
        for c_code, items in sorted(campaign_buckets.items()):
            langs = sorted({it[0]["language"] for it in items})
            peak = max(it[3]["risk_score"] for it in items)
            evt_code = items[0][0]["event_code"]
            evt_name = items[0][0]["event_name"]
            pay_hash = items[0][1]["payment_ref_hash"]
            fraud_cat = items[0][0]["fraud_category"]
            first_ts = min(datetime.fromisoformat(it[0]["timestamp"].replace("Z", "+00:00")) for it in items)
            last_ts = max(datetime.fromisoformat(it[0]["timestamp"].replace("Z", "+00:00")) for it in items)
            title = (
                "Pongal Free Gift ₹99 Disguised Fee Campaign"
                if c_code == "CMP-FLAGSHIP-PONGAL99"
                else f"{evt_name} — {fraud_cat} Cluster ({c_code[-3:]})"
            )

            camp = db.query(Campaign).filter_by(campaign_code=c_code).first()
            if not camp:
                camp = Campaign(
                    campaign_code=c_code,
                    title=title,
                    event_code=evt_code,
                    fraud_category=fraud_cat,
                    payment_ref_hash=pay_hash,
                    languages=langs,
                    record_count=len(items),
                    peak_risk_score=peak,
                    status="Under Review" if c_code == "CMP-FLAGSHIP-PONGAL99" else ("Active" if peak >= 75 else "Under Review"),
                    evolution_summary=f"Observed across {len(langs)} language(s) ({', '.join(langs)}) with {len(items)} semantically correlated variant(s) sharing anonymized reference {pay_hash or 'N/A'}.",
                    first_seen_at=first_ts,
                    last_seen_at=last_ts,
                    is_demo_data=True,
                )
                db.add(camp)
                db.flush()

                # Graph edges
                evt_node = f"evt:{evt_code}"
                pay_node = f"pay:{pay_hash or c_code}"
                notice_ref = items[0][2].get("official_ref") or f"REF-{evt_code}"
                notice_node = f"notice:{notice_ref}"
                cat_node = f"cat:{fraud_cat}"

                edges = [
                    (evt_node, "event", evt_name, cat_node, "category", fraud_cat, "anticipates_risk", 0.9, "Event window increases exposure to this fraud category."),
                    (pay_node, "payment", f"Anon Ref {pay_hash[:12]}", notice_node, "notice", notice_ref, "conflicts_with_notice", 0.96, "Fee requested via external payment link conflicts with official notice."),
                ]
                for r, ext, ver, sc in items[:8]:
                    c_node = f"cnt:{r['content_id']}"
                    ev_node = f"ev:{c_code}:{r['content_id']}"
                    edges.append((c_node, "content", f"{r['content_id']} ({r['language_label']})", pay_node, "payment", f"Anon Ref {pay_hash[:12]}", "shares_payment_ref", 0.92, "Privacy-preserving hash links variant to shared payment destination."))
                    edges.append((c_node, "content", f"{r['content_id']} ({r['language_label']})", evt_node, "event", evt_name, "references_event", 0.85, "Content references this public event window."))
                    if sc["risk_score"] >= 50:
                        edges.append((c_node, "content", f"{r['content_id']} ({r['language_label']})", ev_node, "evidence", f"EV-{r['content_id'][-4:]}", "backed_by_evidence", 0.88, "SHA-256 verified record archived for officer review."))
                for sn, st, sl, tn, tt, tl, rt, w, ex in edges:
                    db.add(CampaignRelationship(
                        campaign_id=camp.id,
                        source_node_id=sn, source_node_type=st, source_label=sl,
                        target_node_id=tn, target_node_type=tt, target_label=tl,
                        relation_type=rt, weight=w, explanation=ex,
                    ))

            # Create alert for each campaign (top item)
            top_r, top_ext, top_ver, top_sc = max(items, key=lambda x: x[3]["risk_score"])
            a_code = f"ALT-2026-{alert_seq:04d}"
            ev_code = f"EVD-2026-{ev_seq:04d}"
            alert_seq += 1
            ev_seq += 1

            status_val = "Officer Review" if alert_seq <= 8 else ("New Alert" if alert_seq <= 11 else "Resolved")
            decision_val = "Confirmed misleading claim" if status_val == "Resolved" else None
            resp_min = round(14.5 + (alert_seq * 3.7) % 28, 1) if status_val == "Resolved" else None

            alert = Alert(
                alert_code=a_code,
                title=title,
                event_code=evt_code,
                campaign_code=c_code,
                content_id=top_r["content_id"],
                official_notice_ref=top_ver.get("official_ref"),
                district=top_r["district"],
                fraud_category=fraud_cat,
                risk_score=top_sc["risk_score"],
                risk_level=top_sc["risk_level"],
                confidence=top_sc["confidence"],
                status=status_val,
                assigned_officer="Duty Officer Supervisor" if status_val != "New Alert" else "Unassigned",
                summary=f"{len(items)} correlated post(s) across {', '.join(langs)} request ₹{top_ext['claimed_fee']} vs official ₹{top_ver.get('official_fee', 0)}.",
                explanation=top_ver.get("summary", ""),
                discrepancy_summary=top_ver.get("discrepancies", []),
                decision=decision_val,
                decision_at=(now - timedelta(hours=alert_seq)) if decision_val else None,
                response_time_minutes=resp_min,
                is_demo_data=True,
                is_flagship=(c_code == "CMP-FLAGSHIP-PONGAL99"),
                created_at=first_ts,
            )
            db.add(alert)
            db.flush()

            db.add(EvidenceRecord(
                evidence_code=ev_code,
                alert_code=a_code,
                content_id=top_r["content_id"],
                content_type=top_r["source_category"],
                original_filename=f"{top_r['content_id'].lower()}.txt",
                original_material=top_r["text"],
                extracted_text=top_ext["sanitized_text"],
                source_reference=top_r["source_category"],
                integrity_hash_sha256=sha256_integrity(top_r["text"]),
                verification_results=top_ver,
                officer_annotations=[{"author": "System", "note": "Automated SHA-256 hash sealed on ingestion.", "ts": now.isoformat()}],
                access_history=[{"actor": "system", "action": "ingested", "ts": now.isoformat()}],
                retention_status="Active (180d)",
                collected_at=first_ts,
                is_demo_data=True,
            ))

            if decision_val:
                db.add(OfficerReview(
                    alert_id=alert.id,
                    alert_code=a_code,
                    reviewer_username="supervisor",
                    reviewer_name="Duty Officer Supervisor",
                    decision=decision_val,
                    comments="Discrepancy verified side-by-side against effective official notice. Approved for awareness drafting.",
                ))
                db.add(Feedback(
                    alert_code=a_code,
                    event_code=evt_code,
                    decision=decision_val,
                    is_false_positive=False,
                    recommended_adjustment="Maintain elevated event-window priority until event end date.",
                    applied=True,
                    submitted_by="supervisor",
                ))

        # 9. Patrol Plans & Tasks
        prev_plan = PatrolPlan(
            plan_code="PLAN-2026-FIXED-01",
            name="Baseline Fixed-Interval Schedule",
            mode="Fixed",
            status="Superseded",
            total_budget=120,
            baseline_reserved=120,
            allocations=[{"event_code": e["event_code"], "event_name": e["name"], "slots": 12, "interval_min": 60} for e in EVENTS_CATALOG],
            change_reason="Uniform fixed polling across all 10 event feeds (12 slots each).",
            coverage_pct=82.5,
        )
        db.add(prev_plan)
        db.flush()

        allocs = []
        raw_weights = [max(10, e["risk_prior"] + max(0, 20 - e["days_to_event"]) * 2) for e in EVENTS_CATALOG]
        w_sum = sum(raw_weights)
        pool = 96  # 80% dynamic; 24 baseline reserved
        used = 0
        for idx, (e, w) in enumerate(zip(EVENTS_CATALOG, raw_weights)):
            slots = int(round((w / w_sum) * pool)) if idx < len(EVENTS_CATALOG) - 1 else (pool - used)
            slots = max(4, slots)
            used += slots
            allocs.append({
                "event_code": e["event_code"],
                "event_name": e["name"],
                "days_to_event": e["days_to_event"],
                "risk_prior": e["risk_prior"],
                "slots": slots,
                "previous_slots": 12,
                "interval_min": 15 if e["days_to_event"] <= 7 else (30 if e["days_to_event"] <= 15 else 60),
                "reason": "Imminent window / high prior" if e["days_to_event"] <= 7 else "Standard event coverage",
            })

        active_plan = PatrolPlan(
            plan_code="PLAN-2026-ADAPT-02",
            name="Event-Aware Adaptive Patrol Plan",
            mode="Adaptive",
            status="Active",
            total_budget=120,
            baseline_reserved=24,
            allocations=allocs,
            change_reason="Shifted slots toward imminent flood relief, Pongal festival, and welfare windows while keeping 20% (24/120) reserved for unrelated feeds.",
            previous_plan_code=prev_plan.plan_code,
            coverage_pct=94.0,
        )
        db.add(active_plan)
        db.flush()

        for i, a in enumerate(allocs[:8]):
            status_t = "Running" if i < 3 else ("Completed" if i < 5 else "Scheduled")
            db.add(PatrolTask(
                task_code=f"TSK-2026-{i+1:03d}",
                plan_id=active_plan.id,
                event_code=a["event_code"],
                source_name=sources[i % len(sources)][1],
                priority="Critical" if a["days_to_event"] <= 3 else ("High" if a["days_to_event"] <= 10 else "Medium"),
                status=status_t,
                assigned_agent="AGT-04" if status_t == "Running" else "AGT-03",
                checks_allocated=a["slots"],
                checks_completed=a["slots"] if status_t == "Completed" else (max(1, a["slots"] // 2) if status_t == "Running" else 0),
                interval_minutes=a["interval_min"],
                rationale=a["reason"],
                started_at=now - timedelta(minutes=35) if status_t in ("Running", "Completed") else None,
                completed_at=now - timedelta(minutes=5) if status_t == "Completed" else None,
            ))

        # 10. Forecasts (7, 15, 30 days) — clearly labelled rule-based when long history unavailable
        for horizon in (7, 15, 30):
            for e in EVENTS_CATALOG[:6]:
                prox_boost = max(0, (horizon - e["days_to_event"]) * 0.6)
                f_score = round(min(96.0, max(20.0, e["risk_prior"] * 0.85 + prox_boost)), 1)
                f_level = "Critical" if f_score >= 75 else ("High" if f_score >= 50 else ("Moderate" if f_score >= 25 else "Low"))
                db.add(Forecast(
                    horizon_days=horizon,
                    event_code=e["event_code"],
                    event_name=e["name"],
                    district=e["districts"][0],
                    risk_score=f_score,
                    risk_level=f_level,
                    method="Rule-Based Event Proximity Assessment",
                    confidence=0.64 if horizon == 7 else (0.56 if horizon == 15 else 0.48),
                    uncertainty_note="Insufficient multi-year historical series; transparent rule-based risk assessment active instead of a trained forecasting model.",
                    contributing_factors=[
                        f"Event proximity ({e['days_to_event']} days)",
                        f"Historical category prior ({e['risk_prior']}/100)",
                        "Observed synthetic campaign volume",
                    ],
                    supporting_observations=14 if horizon == 7 else (28 if horizon == 15 else 42),
                    recommended_priority="Critical" if f_score >= 75 else ("High" if f_score >= 50 else "Medium"),
                ))

        # 11. Sample Agent Executions
        seed_run = "RUN-INIT-001"
        for idx, (aid, aname, task_txt) in enumerate([
            ("AGT-01", "Event Intelligence Agent", "Indexed 10 upcoming Tamil Nadu public events"),
            ("AGT-02", "Threat Anticipation Agent", "Mapped likely fraud vectors per event category"),
            ("AGT-03", "Patrol Planning Agent", "Generated fixed-budget adaptive plan (120 checks)"),
            ("AGT-04", "Content Analysis Agent", "Sanitized 300 synthetic feed records"),
            ("AGT-05", "Multilingual Intelligence Agent", "Processed 100 Tamil, 100 English, 100 Tanglish items"),
            ("AGT-06", "Multimodal Analysis Agent", "Checked image/PDF metadata & integrity hashes"),
            ("AGT-07", "Verification Agent", "Validated claims against date-effective official notices"),
            ("AGT-08", "Campaign Correlation Agent", "Correlated cross-lingual variants via anonymized payment hashes"),
            ("AGT-09", "Intelligence Reporting Agent", "Compiled initial briefing pending officer approval"),
            ("AGT-10", "Feedback Agent", "Synced historical officer verdict weights"),
        ]):
            db.add(AgentExecution(
                run_id=seed_run,
                agent_id=aid,
                agent_name=aname,
                status="completed",
                task=task_txt,
                input_summary="Synthetic demonstration corpus (300 records)",
                output_summary=task_txt,
                duration_ms=round(18.4 + idx * 9.2, 2),
                evidence_refs=[EVENTS_CATALOG[0]["official_ref"]],
                executed_at=now - timedelta(minutes=25 - idx),
            ))

        # 12. Initial Report + PDF
        rpt_code = "RPT-2026-0001"
        pdf_path = settings.REPORT_DIR / f"{rpt_code}.pdf"
        rpt_payload = {
            "report_code": rpt_code,
            "report_type": "Daily intelligence briefing",
            "title": "Daily Cyber Patrol & Event-Risk Briefing",
            "executive_summary": (
                "Adaptive patrol planning monitored 300 synthetic records across Tamil, English, and Tanglish "
                "using a fixed budget of 120 checks. Multiple disguised-fee campaign clusters were flagged for officer review, "
                "led by the Pongal Free Gift ₹99 discrepancy campaign."
            ),
            "key_observations": [
                "Flagship Pongal Free Gift ₹99 discrepancy detected across Tamil, Tanglish, and English variants sharing an anonymized payment reference.",
                "Revised educational admission fee circular (R2) verified consistent post-revision posts without false escalation.",
                "Unverified posts without an in-force notice were held safely as Unverified and scheduled for recheck.",
            ],
            "evidence_refs": ["EVD-2026-0001", "DEMO-NOTICE-PONGAL-2027-01", "DEMO-NOTICE-EDU-2027-03-R2"],
            "risk_assessment": "Elevated risk concentrated in Festivals, Flood Relief, and Welfare Subsidy windows (prototype thresholds active).",
            "recommended_actions": [
                "Authorize duty officer review of pending High/Critical alerts.",
                "Review and approve trilingual public awareness notice drafts prior to outreach.",
            ],
            "limitations": "Prepared exclusively from synthetic demonstration data. External feeds and OCR binaries require deployment configuration.",
            "approval_status": "Pending Officer Approval",
            "generated_by": "AGT-09",
            "is_demo_data": True,
        }
        generate_intelligence_pdf(rpt_payload, pdf_path)
        db.add(Report(
            **{k: v for k, v in rpt_payload.items() if k != "report_code"},
            report_code=rpt_code,
            pdf_path=str(pdf_path),
        ))

        # 13. Trilingual Public Awareness Drafts (mandatory approval workflow!)
        drafts = [
            (
                "AWR-2026-TA-01", "ta", "Tamil",
                "பொங்கல் இலவச பரிசு கட்டண மோசடி எச்சரிக்கை (வரைவு)",
                "இலவச பொங்கல் பரிசுக்காக ₹99 கட்டணம் கோரும் இணைப்புகளை நம்ப வேண்டாம்.",
                "அதிகாரப்பூர்வ அறிவிப்பின்படி பொங்கல் சிறப்பு பரிசுத் தொகுப்பு முற்றிலும் இலவசமானது. ₹99 அல்லது எந்தப் பதிவுக் கட்டணமும் கோரும் செய்திகள், சுவரொட்டிகள் மற்றும் இணைப்புகள் சரிபார்க்கப்படாதவை. அதிகாரப்பூர்வ தளத்தில் மட்டுமே தகவலை உறுதி செய்யவும்.",
                "பொது அறிவிப்பு (மாதிரி): இலவச பொங்கல் பரிசுக்கு ₹99 கட்டணம் செலுத்தக் கோரும் செய்தி அதிகாரப்பூர்வ அறிவிப்புடன் முரண்படுகிறது. பணம் செலுத்துமுன் அதிகாரப்பூர்வ தளத்தில் சரிபார்க்கவும்.",
                "எச்சரிக்கை: இலவச பொங்கல் பரிசுக்கு ரூ.99 கட்டணம் தேவையில்லை. தெரியாத இணைப்பில் பணம் செலுத்த வேண்டாம். அதிகாரப்பூர்வ அறிவிப்பை சரிபார்க்கவும்.",
            ),
            (
                "AWR-2026-EN-01", "en", "English",
                "Festival Free Gift Fee Discrepancy Advisory (Draft)",
                "Do not pay ₹99 to claim a free festival gift. Verify against the official notice first.",
                "The synthetic official circular confirms that the Festival Gift Hamper is provided free of charge (₹0). Circulating notices requesting ₹99 via external links conflict with the official fee schedule. Citizens should avoid unauthorized payment requests and verify directly on official portals.",
                "Public Advisory Draft: Claims requesting ₹99 for a free festival gift contradict the official notice. Do not transfer money via unverified links.",
                "ALERT: Free festival gift requires Rs.0 fee. Ignore Rs.99 payment links. Verify official circulars before paying.",
            ),
            (
                "AWR-2026-TL-01", "ta-en", "Tanglish",
                "Pongal Free Gift ₹99 Warning (Draft)",
                "Free Pongal gift-ku ₹99 kattu nu varra links-la pay pannadheenga!",
                "Official notice padi Pongal Gift Hamper completely FREE (₹0). Aana circulate aagura sila messages ₹99 registration fee kekkudhu. Unknown payment links open panna vendam, official portal la confirm pannunga.",
                "Warning Draft: Pongal free gift claim panna ₹99 GPay/UPI kekkura posts official notice-oda match aagala. Pay pannum mun verify pannunga.",
                "Alert: Pongal free gift-ku Rs.99 fee illa. Fake link la pay pannadheenga. Official notice check pannunga.",
            ),
        ]
        for dcode, lang, label, title, short_w, detail, social, sms in drafts:
            if not db.query(AwarenessDraft).filter_by(draft_code=dcode).first():
                db.add(AwarenessDraft(
                    draft_code=dcode,
                    alert_code="ALT-2026-0001",
                    event_code="EVT-TN-PONGAL-2027",
                    language=lang,
                    language_label=label,
                    title=title,
                    short_warning=short_w,
                    detailed_advisory=detail,
                    social_media_draft=social,
                    sms_warning=sms,
                    printable_text=f"{title}\n\n{short_w}\n\n{detail}\n\nSMS: {sms}",
                    approval_status="Pending Human Approval",
                    is_demo_data=True,
                ))

        # 14. Initial Audit Log
        db.add(AuditLog(
            actor_username="system",
            actor_role="System",
            action="database_initialized",
            resource_type="system",
            resource_id="bootstrap",
            details={"records_seeded": len(raw_records), "events": len(EVENTS_CATALOG), "demo_data": True},
        ))

        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
    print("KALAM KAVALAN database initialized and seeded successfully.")
