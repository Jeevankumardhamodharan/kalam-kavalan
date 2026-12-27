"""Explainable threat scoring, anomaly detection (Isolation Forest), and
privacy-preserving cross-lingual campaign clustering.

Thresholds are configurable prototype defaults requiring validation:
  0-24   Low
  25-49  Moderate
  50-74  High
  75-100 Critical

Risk score and model confidence are intentionally separated. A high score
triggers authorized human review — never an automatic accusation or action.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np

from .multilingual import cross_lingual_similarity

DEFAULT_THRESHOLDS = {
    "moderate": 25,
    "high": 50,
    "critical": 75,
}

# Source reliability priors (lower trust = slightly higher risk contribution)
SOURCE_RISK_BASE = {
    "Official Advisory Feed": 0.0,
    "Approved Public Feed": 3.0,
    "Uploaded PDF Notice": 4.0,
    "Uploaded Screenshot OCR": 5.5,
    "Submitted Scam Message": 6.5,
    "Synthetic Demo Stream": 4.5,
}


def risk_band(score: float, thresholds: dict[str, int] | None = None) -> str:
    th = thresholds or DEFAULT_THRESHOLDS
    if score >= th.get("critical", 75):
        return "Critical"
    if score >= th.get("high", 50):
        return "High"
    if score >= th.get("moderate", 25):
        return "Moderate"
    return "Low"


def select_effective_notice(
    notices: list[dict[str, Any]],
    event_code: str,
    post_timestamp: str | None = None,
) -> dict[str, Any] | None:
    """Return the official notice in force at the timestamp the post appeared.

    Handles revised announcements fairly: a post after a fee revision is checked
    against the revised notice, never an outdated notice.
    """
    matching = [n for n in notices if n.get("event_code") == event_code]
    if not matching:
        return None

    target_dt: datetime | None = None
    if post_timestamp:
        try:
            target_dt = datetime.fromisoformat(post_timestamp.replace("Z", "+00:00"))
        except ValueError:
            target_dt = None

    def _parse(val: str | None) -> datetime | None:
        if not val:
            return None
        try:
            return datetime.fromisoformat(val.replace("Z", "+00:00"))
        except ValueError:
            return None

    if target_dt is not None:
        in_force = []
        for n in matching:
            eff = _parse(n.get("effective_from"))
            if eff is None or eff <= target_dt:
                in_force.append((eff or datetime.min.replace(tzinfo=target_dt.tzinfo), n))
        if in_force:
            in_force.sort(key=lambda x: x[0], reverse=True)
            return in_force[0][1]

    matching.sort(key=lambda n: n.get("effective_from") or "", reverse=True)
    return matching[0]


def verify_claim_against_notice(
    extracted: dict[str, Any],
    notice: dict[str, Any] | None,
) -> dict[str, Any]:
    """Compare extracted claim fields against an in-force official notice."""
    if notice is None:
        return {
            "status": "Unverified",
            "has_notice": False,
            "fee_discrepancy": False,
            "discrepancies": [],
            "official_fee": None,
            "claimed_fee": extracted.get("claimed_fee", 0),
            "official_ref": None,
            "summary": "No matching official notice found in index for this date. Held as Unverified and scheduled for recheck.",
        }

    discrepancies: list[dict[str, Any]] = []
    claimed_fee = int(extracted.get("claimed_fee") or 0)
    official_fee = int(notice.get("official_fee") or 0)

    if claimed_fee != official_fee:
        if claimed_fee > official_fee:
            severity = "critical" if official_fee == 0 and claimed_fee > 0 else "high"
            discrepancies.append({
                "field": "Registration / Processing Fee",
                "claimed": f"₹{claimed_fee}" + (" (with 'free' claim)" if extracted.get("claims_free") else ""),
                "official": f"₹{official_fee} (Free)" if official_fee == 0 else f"₹{official_fee}",
                "severity": severity,
                "explanation": f"Claim demands ₹{claimed_fee}, exceeding the in-force official fee of ₹{official_fee}.",
            })
        elif claimed_fee > 0:
            discrepancies.append({
                "field": "Fee Amount Mismatch",
                "claimed": f"₹{claimed_fee}",
                "official": f"₹{official_fee}",
                "severity": "medium",
                "explanation": "Quoted fee does not match the official notice in force on this date.",
            })

    official_url = (notice.get("official_url") or "").lower().rstrip("/")
    claim_urls = [u.lower().rstrip("/") for u in extracted.get("urls") or []]
    if claim_urls and official_url:
        if not any(official_url.split("://")[-1].split("/")[0] in u for u in claim_urls):
            discrepancies.append({
                "field": "Payment / Portal Destination",
                "claimed": extracted.get("payment_url_masked") or "External link",
                "official": notice.get("official_url"),
                "severity": "high",
                "explanation": "External payment link does not match the official notice domain.",
            })

    if extracted.get("upi_detected"):
        discrepancies.append({
            "field": "Unofficial Payment Channel",
            "claimed": "Direct UPI handle requested",
            "official": "Authorized portal only",
            "severity": "high",
            "explanation": "Direct UPI payment requests are not listed in the official notice.",
        })

    if extracted.get("impersonation_hits"):
        discrepancies.append({
            "field": "Notice Style / Reference Integrity",
            "claimed": "Imitation/copied notice cues detected",
            "official": notice.get("reference_code"),
            "severity": "medium",
            "explanation": "Text contains cues suggesting a copied or unofficial imitation of a circular.",
        })

    if discrepancies:
        high_or_crit = any(d["severity"] in ("high", "critical") for d in discrepancies)
        status = "Discrepancy Detected" if high_or_crit else "Needs Verification"
        summary = f"{len(discrepancies)} discrepancy item(s) found against {notice.get('reference_code')}."
    else:
        status = "Verified Consistent"
        summary = f"Claimed fee (₹{claimed_fee}) and portal align with {notice.get('reference_code')} in force."

    return {
        "status": status,
        "has_notice": True,
        "fee_discrepancy": claimed_fee > official_fee,
        "discrepancies": discrepancies,
        "official_fee": official_fee,
        "claimed_fee": claimed_fee,
        "official_ref": notice.get("reference_code"),
        "notice_title": notice.get("title"),
        "official_url": notice.get("official_url"),
        "effective_from": notice.get("effective_from"),
        "summary": summary,
    }


def score_content(
    extracted: dict[str, Any],
    verification: dict[str, Any],
    event_risk_prior: float = 50.0,
    days_to_event: int = 10,
    cluster_size: int = 1,
    source_category: str = "Approved Public Feed",
    historical_pattern_score: float = 0.0,
    thresholds: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Compute explainable 0-100 risk score with exact additive contributions
    and a SEPARATE model confidence score [0, 1].
    """
    # 1. Event relevance (0 - 15)
    proximity_factor = max(0.25, min(1.0, (30 - max(0, days_to_event)) / 30.0))
    event_pts = round((event_risk_prior / 100.0) * 10.0 + proximity_factor * 5.0, 1)

    # 2. Claim inconsistency / fee discrepancy (0 - 32)
    if verification.get("fee_discrepancy"):
        claimed = verification.get("claimed_fee") or 0
        official = verification.get("official_fee") or 0
        if official == 0 and claimed > 0:
            inconsistency_pts = 30.0
        else:
            inconsistency_pts = min(30.0, 16.0 + (claimed - official) * 0.04)
        if extracted.get("claims_free") and claimed > 0:
            inconsistency_pts = min(32.0, inconsistency_pts + 2.0)
    elif not verification.get("has_notice"):
        inconsistency_pts = 6.0  # unverified != proven fraud
    elif verification.get("status") == "Verified Consistent":
        inconsistency_pts = 0.0
    else:
        inconsistency_pts = 10.0
    inconsistency_pts = round(inconsistency_pts, 1)

    # 3. Unofficial payment request (0 - 20)
    has_url_mismatch = any(d["field"] == "Payment / Portal Destination" for d in verification.get("discrepancies", []))
    payment_pts = 0.0
    if has_url_mismatch:
        payment_pts += 12.0
    if extracted.get("has_payment_request") and verification.get("fee_discrepancy"):
        payment_pts += 6.0
    if extracted.get("upi_detected"):
        payment_pts += 2.0
    payment_pts = round(min(20.0, payment_pts), 1)

    # 4. Unusual repetition / semantic campaign cluster (0 - 12)
    repetition_pts = round(min(12.0, max(0, cluster_size - 1) * 3.5), 1)

    # 5. Urgency & impersonation cues (0 - 8)
    urg = min(4.0, len(extracted.get("urgency_hits") or []) * 1.8)
    imp = min(4.0, len(extracted.get("impersonation_hits") or []) * 2.5)
    urgency_pts = round(urg + imp, 1)

    # 6. Source reliability adjustment (0 - 7)
    # Reduced sharply if official notice verifies consistency
    raw_src = SOURCE_RISK_BASE.get(source_category, 4.0)
    source_pts = round(raw_src * (0.2 if verification.get("status") == "Verified Consistent" else 1.0), 1)

    # 7. Historical pattern relevance (0 - 6)
    hist_pts = round(min(6.0, max(0.0, historical_pattern_score)), 1)

    # Cap negative override: verified consistent content stays Low even if shared link!
    total_raw = event_pts + inconsistency_pts + payment_pts + repetition_pts + urgency_pts + source_pts + hist_pts
    if verification.get("status") == "Verified Consistent":
        total = min(21.0, round(total_raw * 0.35, 1))
    elif not verification.get("has_notice"):
        total = min(46.0, round(total_raw, 1))  # hold in Low/Moderate unverified band
    else:
        total = min(100.0, max(0.0, round(total_raw, 1)))

    # Separate confidence score: depends on notice availability, language detection, extraction clarity
    conf = 0.55
    if verification.get("has_notice"):
        conf += 0.22
    if extracted.get("language_confidence", 0.5) > 0.75:
        conf += 0.10
    if extracted.get("payment_ref_hash"):
        conf += 0.06
    if extracted.get("claimed_fee", 0) > 0 or verification.get("status") == "Verified Consistent":
        conf += 0.05
    if extracted.get("injection_detected"):
        conf -= 0.10
    confidence = round(max(0.30, min(0.97, conf)), 2)

    breakdown = [
        {"factor": "Claim & Fee Inconsistency", "contribution": inconsistency_pts, "max": 32.0,
         "detail": verification.get("summary", "No discrepancy detected.")},
        {"factor": "Unofficial Payment Request", "contribution": payment_pts, "max": 20.0,
         "detail": "External payment destination mismatches official notice." if has_url_mismatch else "No unauthorized payment channel conflict."},
        {"factor": "Event Relevance & Proximity", "contribution": event_pts, "max": 15.0,
         "detail": f"Event risk prior {event_risk_prior:.0f}/100, proximity {days_to_event}d."},
        {"factor": "Semantic Campaign Repetition", "contribution": repetition_pts, "max": 12.0,
         "detail": f"Cluster size: {cluster_size} related record(s) across languages."},
        {"factor": "Urgency & Impersonation Cues", "contribution": urgency_pts, "max": 8.0,
         "detail": f"Urgency terms: {len(extracted.get('urgency_hits') or [])}; imitation cues: {len(extracted.get('impersonation_hits') or [])}."},
        {"factor": "Source Verification Tier", "contribution": source_pts, "max": 7.0,
         "detail": f"Source category: {source_category}."},
        {"factor": "Historical Pattern Match", "contribution": hist_pts, "max": 6.0,
         "detail": "Prior similar confirmed misleading patterns."},
    ]

    band = risk_band(total, thresholds)
    return {
        "risk_score": total,
        "risk_level": band,
        "confidence": confidence,
        "shap_method": "exact_additive_feature_attribution",
        "prototype_thresholds_note": "Prototype thresholds (0-24 Low, 25-49 Moderate, 50-74 High, 75-100 Critical) requiring field validation.",
        "breakdown": breakdown,
        "requires_human_review": total >= (thresholds or DEFAULT_THRESHOLDS).get("high", 50),
    }


def detect_anomalies_isolation_forest(feature_matrix: list[list[float]], contamination: float = 0.12) -> list[dict[str, Any]]:
    """Run scikit-learn IsolationForest over numeric content/event telemetry vectors."""
    if not feature_matrix:
        return []
    X = np.asarray(feature_matrix, dtype=float)
    if len(X) < 6:
        return [{"is_anomaly": False, "anomaly_score": 0.0, "method": "insufficient_samples"} for _ in X]

    try:
        from sklearn.ensemble import IsolationForest
        iso = IsolationForest(n_estimators=100, contamination=min(0.45, max(0.05, contamination)), random_state=42)
        preds = iso.fit_predict(X)
        raw_scores = -iso.decision_function(X)
        # Normalize to 0..1
        lo, hi = float(np.min(raw_scores)), float(np.max(raw_scores))
        denom = (hi - lo) if hi > lo else 1.0
        return [
            {
                "is_anomaly": bool(preds[i] == -1),
                "anomaly_score": round(float((raw_scores[i] - lo) / denom), 3),
                "method": "sklearn_isolation_forest",
            }
            for i in range(len(X))
        ]
    except Exception:
        # Robust z-score fallback
        means = np.mean(X, axis=0)
        stds = np.std(X, axis=0) + 1e-6
        z = np.max(np.abs((X - means) / stds), axis=1)
        return [
            {"is_anomaly": bool(v > 2.2), "anomaly_score": round(min(1.0, float(v / 4.0)), 3), "method": "zscore_fallback"}
            for v in z
        ]


def cluster_campaign_records(records: list[dict[str, Any]], similarity_threshold: float = 0.56) -> list[list[int]]:
    """Group semantically related records across Tamil, English, and Tanglish.

    Uses union-find over cross-lingual concept cosine similarity + shared
    anonymized payment hash. Keeps privacy-preserving hashes only (no PII).
    """
    n = len(records)
    if n == 0:
        return []
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i in range(n):
        for j in range(i + 1, n):
            ri, rj = records[i], records[j]
            # Exact shared anonymized payment reference + non-zero or matching fee
            same_pay = bool(ri.get("payment_ref_hash") and ri.get("payment_ref_hash") == rj.get("payment_ref_hash"))
            if same_pay and ri.get("event_code") == rj.get("event_code"):
                if (ri.get("claimed_fee", 0) or 0) == (rj.get("claimed_fee", 0) or 0):
                    union(i, j)
                    continue
            if ri.get("event_code") != rj.get("event_code"):
                continue
            sim = cross_lingual_similarity(ri, rj)
            if sim >= similarity_threshold:
                union(i, j)

    groups: dict[int, list[int]] = {}
    for idx in range(n):
        groups.setdefault(find(idx), []).append(idx)
    return list(groups.values())
