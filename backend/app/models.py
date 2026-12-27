"""Normalized 24-table relational schema for KALAM KAVALAN.

Tables:
  1. roles
  2. permissions
  3. users
  4. event_categories
  5. events
  6. data_sources
  7. patrol_plans
  8. patrol_tasks
  9. agent_executions
 10. content_records
 11. extracted_claims
 12. official_notices
 13. threat_assessments
 14. campaigns
 15. campaign_relationships
 16. evidence_records
 17. alerts
 18. officer_reviews
 19. feedback
 20. forecasts
 21. reports
 22. awareness_drafts
 23. audit_logs
 24. system_settings
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column("role_id", Integer, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    Column("permission_id", Integer, ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True),
)


class Role(Base):
    __tablename__ = "roles"
    id = Column(Integer, primary_key=True)
    name = Column(String(64), unique=True, nullable=False, index=True)
    description = Column(String(255), default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    permissions = relationship("Permission", secondary=role_permissions, back_populates="roles")


class Permission(Base):
    __tablename__ = "permissions"
    id = Column(Integer, primary_key=True)
    code = Column(String(80), unique=True, nullable=False, index=True)
    description = Column(String(255), default="")
    roles = relationship("Role", secondary=role_permissions, back_populates="permissions")


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String(80), unique=True, nullable=False, index=True)
    email = Column(String(160), unique=True, nullable=False)
    full_name = Column(String(120), nullable=False)
    badge_code = Column(String(40), default="")
    hashed_password = Column(String(255), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False)
    is_active = Column(Boolean, default=True)
    mfa_enabled = Column(Boolean, default=False)
    mfa_secret = Column(String(64), default="")
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    role = relationship("Role")


class EventCategory(Base):
    __tablename__ = "event_categories"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    slug = Column(String(80), unique=True, nullable=False)
    default_risk_weight = Column(Float, default=1.0)
    description = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Event(Base):
    __tablename__ = "events"
    id = Column(Integer, primary_key=True)
    event_code = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(180), nullable=False)
    category_id = Column(Integer, ForeignKey("event_categories.id"), nullable=True)
    category_name = Column(String(100), nullable=False, index=True)
    start_date = Column(String(20), nullable=False)
    end_date = Column(String(20), nullable=False)
    districts = Column(JSON, default=list)
    official_reference = Column(String(160), default="")
    associated_fraud_categories = Column(JSON, default=list)
    historical_observations = Column(JSON, default=dict)
    risk_score = Column(Float, default=50.0)
    patrol_priority = Column(String(24), default="Medium")
    verification_status = Column(String(40), default="Verified")
    risk_explanation = Column(Text, default="")
    is_demo_data = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class DataSource(Base):
    __tablename__ = "data_sources"
    id = Column(Integer, primary_key=True)
    source_code = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(140), nullable=False)
    source_type = Column(String(80), nullable=False)
    authorization_status = Column(String(40), default="Authorized")
    availability_status = Column(String(30), default="Online")
    trust_score = Column(Float, default=0.8)
    poll_interval_min = Column(Integer, default=60)
    last_successful_check = Column(DateTime(timezone=True), nullable=True)
    records_ingested = Column(Integer, default=0)
    error_message = Column(Text, default="")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class PatrolPlan(Base):
    __tablename__ = "patrol_plans"
    id = Column(Integer, primary_key=True)
    plan_code = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(160), nullable=False)
    mode = Column(String(30), default="Adaptive")  # Adaptive | Fixed
    status = Column(String(30), default="Active")  # Active | Superseded | Draft
    total_budget = Column(Integer, default=120)
    baseline_reserved = Column(Integer, default=24)
    allocations = Column(JSON, default=list)
    change_reason = Column(Text, default="")
    officer_override = Column(Boolean, default=False)
    override_note = Column(Text, default="")
    previous_plan_code = Column(String(64), nullable=True)
    coverage_pct = Column(Float, default=0.0)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class PatrolTask(Base):
    __tablename__ = "patrol_tasks"
    id = Column(Integer, primary_key=True)
    task_code = Column(String(64), unique=True, nullable=False, index=True)
    plan_id = Column(Integer, ForeignKey("patrol_plans.id"), nullable=True)
    event_code = Column(String(64), nullable=True, index=True)
    source_name = Column(String(140), default="Approved Public Feed")
    priority = Column(String(24), default="Medium")
    status = Column(String(32), default="Scheduled", index=True)  # Scheduled | Running | Paused | Completed | Stopped
    assigned_agent = Column(String(32), default="AGT-03")
    checks_allocated = Column(Integer, default=10)
    checks_completed = Column(Integer, default=0)
    interval_minutes = Column(Integer, default=30)
    rationale = Column(Text, default="")
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class AgentExecution(Base):
    __tablename__ = "agent_executions"
    id = Column(Integer, primary_key=True)
    run_id = Column(String(64), nullable=False, index=True)
    agent_id = Column(String(24), nullable=False, index=True)
    agent_name = Column(String(120), nullable=False)
    status = Column(String(32), default="completed")
    task = Column(String(240), default="")
    input_summary = Column(Text, default="")
    output_summary = Column(Text, default="")
    duration_ms = Column(Float, default=0.0)
    retry_count = Column(Integer, default=0)
    evidence_refs = Column(JSON, default=list)
    error_detail = Column(Text, default="")
    executed_at = Column(DateTime(timezone=True), default=utcnow, index=True)


class OfficialNotice(Base):
    __tablename__ = "official_notices"
    id = Column(Integer, primary_key=True)
    reference_code = Column(String(80), unique=True, nullable=False, index=True)
    event_code = Column(String(64), nullable=False, index=True)
    title = Column(String(220), nullable=False)
    issuing_authority = Column(String(160), default="Public Department (Synthetic Demo)")
    official_fee = Column(Integer, default=0)
    eligibility_summary = Column(Text, default="")
    deadline_date = Column(String(20), default="")
    official_url = Column(String(255), default="")
    notice_text = Column(Text, nullable=False)
    effective_from = Column(DateTime(timezone=True), nullable=False)
    version = Column(Integer, default=1)
    is_demo_data = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class ContentRecord(Base):
    __tablename__ = "content_records"
    id = Column(Integer, primary_key=True)
    content_id = Column(String(64), unique=True, nullable=False, index=True)
    source_category = Column(String(80), nullable=False, index=True)
    event_code = Column(String(64), nullable=True, index=True)
    event_name = Column(String(180), default="")
    language = Column(String(16), nullable=False, index=True)  # ta | en | ta-en
    language_label = Column(String(32), default="English")
    district = Column(String(80), default="Chennai", index=True)
    raw_text = Column(Text, nullable=False)
    sanitized_text = Column(Text, nullable=False)
    injection_detected = Column(Boolean, default=False)
    payment_url_masked = Column(String(255), default="")
    payment_ref_hash = Column(String(64), default="", index=True)
    detected_fraud_category = Column(String(100), default="None")
    risk_score = Column(Float, default=0.0, index=True)
    risk_level = Column(String(24), default="Low", index=True)
    confidence = Column(Float, default=0.5)
    verification_status = Column(String(40), default="Pending", index=True)
    assigned_agent = Column(String(24), default="AGT-05")
    campaign_code = Column(String(64), default="", index=True)
    ground_truth_label = Column(Integer, nullable=True)  # Only populated for synthetic benchmark
    variant_type = Column(String(64), default="live")
    is_demo_data = Column(Boolean, default=True, index=True)
    is_flagship = Column(Boolean, default=False)
    evidence_available = Column(Boolean, default=False)
    observed_at = Column(DateTime(timezone=True), default=utcnow, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        Index("ix_content_event_lang", "event_code", "language"),
    )


class ExtractedClaim(Base):
    __tablename__ = "extracted_claims"
    id = Column(Integer, primary_key=True)
    content_record_id = Column(Integer, ForeignKey("content_records.id", ondelete="CASCADE"), nullable=False, index=True)
    claimed_fee = Column(Integer, default=0)
    claims_free = Column(Boolean, default=False)
    official_ref = Column(String(80), default="")
    payment_ref_hash = Column(String(64), default="", index=True)
    upi_detected = Column(Boolean, default=False)
    urgency_hits = Column(JSON, default=list)
    impersonation_hits = Column(JSON, default=list)
    concepts = Column(JSON, default=list)
    concept_counts = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class ThreatAssessment(Base):
    __tablename__ = "threat_assessments"
    id = Column(Integer, primary_key=True)
    content_record_id = Column(Integer, ForeignKey("content_records.id", ondelete="CASCADE"), nullable=False, index=True)
    risk_score = Column(Float, nullable=False)
    risk_level = Column(String(24), nullable=False)
    confidence = Column(Float, nullable=False)
    breakdown = Column(JSON, default=list)
    discrepancies = Column(JSON, default=list)
    anomaly_score = Column(Float, default=0.0)
    is_anomaly = Column(Boolean, default=False)
    official_notice_ref = Column(String(80), nullable=True)
    shap_method = Column(String(64), default="exact_additive_feature_attribution")
    prototype_notice = Column(String(255), default="Prototype thresholds requiring field validation.")
    assessed_at = Column(DateTime(timezone=True), default=utcnow)


class Campaign(Base):
    __tablename__ = "campaigns"
    id = Column(Integer, primary_key=True)
    campaign_code = Column(String(64), unique=True, nullable=False, index=True)
    title = Column(String(200), nullable=False)
    event_code = Column(String(64), nullable=True, index=True)
    fraud_category = Column(String(100), default="Unknown")
    payment_ref_hash = Column(String(64), default="", index=True)
    languages = Column(JSON, default=list)
    record_count = Column(Integer, default=0)
    peak_risk_score = Column(Float, default=0.0)
    status = Column(String(40), default="Active")  # Active | Under Review | Confirmed | Dismissed
    evolution_summary = Column(Text, default="")
    first_seen_at = Column(DateTime(timezone=True), default=utcnow)
    last_seen_at = Column(DateTime(timezone=True), default=utcnow)
    is_demo_data = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class CampaignRelationship(Base):
    __tablename__ = "campaign_relationships"
    id = Column(Integer, primary_key=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True)
    source_node_id = Column(String(120), nullable=False)
    source_node_type = Column(String(48), nullable=False)
    source_label = Column(String(180), nullable=False)
    target_node_id = Column(String(120), nullable=False)
    target_node_type = Column(String(48), nullable=False)
    target_label = Column(String(180), nullable=False)
    relation_type = Column(String(80), nullable=False)
    weight = Column(Float, default=1.0)
    explanation = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Alert(Base):
    __tablename__ = "alerts"
    id = Column(Integer, primary_key=True)
    alert_code = Column(String(64), unique=True, nullable=False, index=True)
    title = Column(String(220), nullable=False)
    event_code = Column(String(64), nullable=True, index=True)
    campaign_code = Column(String(64), nullable=True, index=True)
    content_id = Column(String(64), nullable=True, index=True)
    official_notice_ref = Column(String(80), nullable=True)
    district = Column(String(80), default="Chennai", index=True)
    fraud_category = Column(String(100), default="Unauthorized Fee")
    risk_score = Column(Float, default=0.0, index=True)
    risk_level = Column(String(24), default="High", index=True)
    confidence = Column(Float, default=0.5)
    status = Column(String(48), default="New Alert", index=True)
    # Lifecycle: New Alert | Evidence Collection | AI Verification | Officer Review | Resolved | Dismissed
    assigned_officer = Column(String(120), default="Unassigned")
    summary = Column(Text, default="")
    explanation = Column(Text, default="")
    discrepancy_summary = Column(JSON, default=list)
    decision = Column(String(80), nullable=True)
    decision_at = Column(DateTime(timezone=True), nullable=True)
    response_time_minutes = Column(Float, nullable=True)
    is_demo_data = Column(Boolean, default=True)
    is_flagship = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class EvidenceRecord(Base):
    __tablename__ = "evidence_records"
    id = Column(Integer, primary_key=True)
    evidence_code = Column(String(64), unique=True, nullable=False, index=True)
    alert_code = Column(String(64), nullable=True, index=True)
    content_id = Column(String(64), nullable=True, index=True)
    content_type = Column(String(64), default="Text Submission")
    original_filename = Column(String(200), default="")
    stored_path = Column(String(255), default="")
    original_material = Column(Text, default="")
    extracted_text = Column(Text, default="")
    source_reference = Column(String(200), default="")
    integrity_hash_sha256 = Column(String(64), nullable=False)
    verification_results = Column(JSON, default=dict)
    officer_annotations = Column(JSON, default=list)
    access_history = Column(JSON, default=list)
    version = Column(Integer, default=1)
    retention_status = Column(String(40), default="Active (180d)")
    redacted_export_ready = Column(Boolean, default=True)
    collected_at = Column(DateTime(timezone=True), default=utcnow)
    is_demo_data = Column(Boolean, default=True)


class OfficerReview(Base):
    __tablename__ = "officer_reviews"
    id = Column(Integer, primary_key=True)
    alert_id = Column(Integer, ForeignKey("alerts.id", ondelete="CASCADE"), nullable=False, index=True)
    alert_code = Column(String(64), nullable=False, index=True)
    reviewer_username = Column(String(80), nullable=False)
    reviewer_name = Column(String(120), nullable=False)
    decision = Column(String(80), nullable=False)
    # False positive | Insufficient evidence | Confirmed misleading claim | Further investigation required
    comments = Column(Text, default="")
    escalated_to = Column(String(120), default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Feedback(Base):
    __tablename__ = "feedback"
    id = Column(Integer, primary_key=True)
    alert_code = Column(String(64), nullable=True, index=True)
    event_code = Column(String(64), nullable=True)
    decision = Column(String(80), nullable=False)
    is_false_positive = Column(Boolean, default=False)
    recommended_adjustment = Column(Text, default="")
    applied = Column(Boolean, default=False)
    submitted_by = Column(String(80), default="system")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Forecast(Base):
    __tablename__ = "forecasts"
    id = Column(Integer, primary_key=True)
    horizon_days = Column(Integer, nullable=False, index=True)  # 7 | 15 | 30
    event_code = Column(String(64), nullable=True)
    event_name = Column(String(180), default="")
    district = Column(String(80), default="All Districts")
    risk_score = Column(Float, nullable=False)
    risk_level = Column(String(24), nullable=False)
    method = Column(String(80), default="Rule-Based Event Proximity Assessment")
    confidence = Column(Float, default=0.65)
    uncertainty_note = Column(Text, default="Insufficient long-term historical series; rule-based risk assessment active.")
    contributing_factors = Column(JSON, default=list)
    supporting_observations = Column(Integer, default=0)
    recommended_priority = Column(String(24), default="High")
    generated_at = Column(DateTime(timezone=True), default=utcnow)


class Report(Base):
    __tablename__ = "reports"
    id = Column(Integer, primary_key=True)
    report_code = Column(String(64), unique=True, nullable=False, index=True)
    report_type = Column(String(100), nullable=False, index=True)
    title = Column(String(220), nullable=False)
    executive_summary = Column(Text, default="")
    key_observations = Column(JSON, default=list)
    evidence_refs = Column(JSON, default=list)
    risk_assessment = Column(Text, default="")
    recommended_actions = Column(JSON, default=list)
    limitations = Column(Text, default="")
    approval_status = Column(String(40), default="Pending Officer Approval")
    approved_by = Column(String(80), nullable=True)
    pdf_path = Column(String(255), default="")
    generated_by = Column(String(80), default="system")
    is_demo_data = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class AwarenessDraft(Base):
    __tablename__ = "awareness_drafts"
    id = Column(Integer, primary_key=True)
    draft_code = Column(String(64), unique=True, nullable=False, index=True)
    alert_code = Column(String(64), nullable=True)
    event_code = Column(String(64), nullable=True)
    language = Column(String(16), nullable=False)  # ta | en | ta-en
    language_label = Column(String(32), default="Tamil")
    title = Column(String(220), nullable=False)
    short_warning = Column(Text, default="")
    detailed_advisory = Column(Text, default="")
    social_media_draft = Column(Text, default="")
    sms_warning = Column(String(320), default="")
    printable_text = Column(Text, default="")
    approval_status = Column(String(40), default="Pending Human Approval")
    # Draft | Pending Human Approval | Approved for Outreach | Rejected
    approved_by = Column(String(80), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    is_demo_data = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    actor_username = Column(String(80), nullable=False, index=True)
    actor_role = Column(String(40), default="System")
    action = Column(String(120), nullable=False, index=True)
    resource_type = Column(String(80), default="")
    resource_id = Column(String(80), default="")
    status = Column(String(32), default="success")
    ip_address = Column(String(64), default="local")
    details = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)


class SystemSetting(Base):
    __tablename__ = "system_settings"
    id = Column(Integer, primary_key=True)
    key = Column(String(100), unique=True, nullable=False, index=True)
    value = Column(JSON, default=dict)
    description = Column(String(255), default="")
    updated_by = Column(String(80), default="system")
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    __table_args__ = (UniqueConstraint("key", name="uq_system_settings_key"),)
