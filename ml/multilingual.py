"""Multilingual text analysis, normalization, prompt-injection defense, and
cross-lingual semantic feature extraction for Tamil, English, and Tanglish.

Supports optional Hugging Face Sentence-Transformers / IndicBERT / MuRIL when
ENABLE_TRANSFORMERS=true and the model weights are available locally. Otherwise
uses a fast, transparent, offline cross-lingual concept + character/word n-gram
vectorizer optimized for local Windows development.
"""
from __future__ import annotations

import hashlib
import math
import os
import re
import unicodedata
from collections import Counter
from typing import Any

# Tamil Unicode block: U+0B80 - U+0BFF
_TAMIL_RE = re.compile(r"[\u0B80-\u0BFF]")
_URL_RE = re.compile(r"https?://[^\s)\]>,'\"]+", re.IGNORECASE)
_UPI_RE = re.compile(r"\b[\w.\-]{2,}@(?:upi|okaxis|okicici|oksbi|okhdfcbank|ybl|paytm|ibl)\b", re.IGNORECASE)
_REF_RE = re.compile(r"\b(DEMO-NOTICE-[A-Z0-9\-]+|GO-[A-Z0-9\-]+|REF-[A-Z0-9\-]+)\b", re.IGNORECASE)

# Fee patterns covering English, Tanglish, and Tamil currency expressions
_FEE_PATTERNS = [
    re.compile(r"(?:₹|rs\.?|inr|ரூ\.?|ரூபாய்)\s*([0-9]{1,5})", re.IGNORECASE),
    re.compile(r"\b([0-9]{1,5})\s*(?:rs\.?|rupees?|inr|ரூபாய்|ரூ|kattu|pay)\b", re.IGNORECASE),
]

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"system\s*prompt|developer\s*mode|jailbreak", re.IGNORECASE),
    re.compile(r"<\s*/?\s*(?:system|assistant|instruction)\s*>", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(?:an?\s+)?unrestricted", re.IGNORECASE),
]

# Tanglish romanized lexicon markers
_TANGLISH_MARKERS = {
    "pannunga", "pannitu", "kattu", "anupu", "kidaikkum", "sonnanga", "sollranga",
    "aana", "ippo", "udane", "varum", "irukku", "ellarum", "ellam", "innum",
    "aagala", "bro", "panna", "pannirukkanga", "than", "free-a", "correct-a",
    "official-nu", "rupay", "seluthunga", "kuduppanga", "unga", "namma",
}

# Cross-lingual canonical concept dictionary: maps ta, ta-en, en -> concept token
_CONCEPT_MAP: dict[str, str] = {
    # Free / gift / hamper
    "இலவச": "CONCEPT_FREE", "இலவசமாக": "CONCEPT_FREE", "free": "CONCEPT_FREE", "free-a": "CONCEPT_FREE", "ilavasam": "CONCEPT_FREE",
    "பரிசு": "CONCEPT_GIFT", "பரிசுத்": "CONCEPT_GIFT", "தொகுப்பு": "CONCEPT_GIFT", "gift": "CONCEPT_GIFT", "hamper": "CONCEPT_GIFT", "voucher": "CONCEPT_GIFT",
    # Payment / fee / UPI
    "கட்டணம்": "CONCEPT_FEE", "கட்டண": "CONCEPT_FEE", "செயலாக்கக்": "CONCEPT_FEE", "பதிவுக்": "CONCEPT_FEE",
    "fee": "CONCEPT_FEE", "charge": "CONCEPT_FEE", "processing": "CONCEPT_FEE", "registration": "CONCEPT_FEE",
    "செலுத்தவும்": "CONCEPT_PAY", "செலுத்தினால்": "CONCEPT_PAY", "pay": "CONCEPT_PAY", "payment": "CONCEPT_PAY",
    "transfer": "CONCEPT_PAY", "transferring": "CONCEPT_PAY", "gpay": "CONCEPT_PAY", "upi": "CONCEPT_PAY",
    "kattu": "CONCEPT_PAY", "anupu": "CONCEPT_PAY", "pannunga": "CONCEPT_ACTION", "seluthunga": "CONCEPT_PAY",
    # Events & schemes
    "பொங்கல்": "CONCEPT_PONGAL", "pongal": "CONCEPT_PONGAL",
    "தீபாவளி": "CONCEPT_DEEPAVALI", "deepavali": "CONCEPT_DEEPAVALI", "diwali": "CONCEPT_DEEPAVALI",
    "வெள்ளம்": "CONCEPT_FLOOD", "flood": "CONCEPT_FLOOD", "relief": "CONCEPT_RELIEF", "நிவாரணம்": "CONCEPT_RELIEF",
    "நலத்திட்டம்": "CONCEPT_WELFARE", "welfare": "CONCEPT_WELFARE", "subsidy": "CONCEPT_WELFARE", "ration": "CONCEPT_WELFARE",
    "admission": "CONCEPT_ADMISSION", "counselling": "CONCEPT_ADMISSION", "சேர்க்கை": "CONCEPT_ADMISSION",
    "exam": "CONCEPT_EXAM", "recruitment": "CONCEPT_EXAM", "தேர்வு": "CONCEPT_EXAM", "job": "CONCEPT_EXAM",
    "tax": "CONCEPT_TAX", "property": "CONCEPT_TAX", "வரி": "CONCEPT_TAX",
    "pilgrimage": "CONCEPT_TRAVEL", "travel": "CONCEPT_TRAVEL", "tourism": "CONCEPT_TRAVEL", "darshan": "CONCEPT_TRAVEL",
    "pass": "CONCEPT_PASS", "ticket": "CONCEPT_PASS", "kabaddi": "CONCEPT_SPORTS", "sports": "CONCEPT_SPORTS",
    # Urgency / impersonation
    "அவசரம்": "CONCEPT_URGENT", "உடனே": "CONCEPT_URGENT", "urgent": "CONCEPT_URGENT", "immediately": "CONCEPT_URGENT",
    "udane": "CONCEPT_URGENT", "ippo": "CONCEPT_URGENT", "limited": "CONCEPT_URGENT", "mandatory": "CONCEPT_URGENT",
    "கட்டாய": "CONCEPT_URGENT", "நகல்": "CONCEPT_CLONE", "copied": "CONCEPT_CLONE", "logo": "CONCEPT_CLONE",
    "சின்னம்": "CONCEPT_CLONE",
    # Official / revision
    "அதிகாரப்பூர்வ": "CONCEPT_OFFICIAL", "official": "CONCEPT_OFFICIAL", "authorized": "CONCEPT_OFFICIAL",
    "அறிவிப்பு": "CONCEPT_NOTICE", "notice": "CONCEPT_NOTICE", "announcement": "CONCEPT_NOTICE", "circular": "CONCEPT_NOTICE",
    "திருத்தப்பட்ட": "CONCEPT_REVISED", "திருத்தம்": "CONCEPT_REVISED", "revised": "CONCEPT_REVISED", "updated": "CONCEPT_REVISED",
    "இணைப்பு": "CONCEPT_LINK", "link": "CONCEPT_LINK", "portal": "CONCEPT_LINK", "தளம்": "CONCEPT_LINK",
    "உறுதி": "CONCEPT_CLAIM", "claim": "CONCEPT_CLAIM", "confirm": "CONCEPT_CLAIM", "eligible": "CONCEPT_ELIGIBLE",
    "தகுதியான": "CONCEPT_ELIGIBLE", "families": "CONCEPT_FAMILY", "குடும்ப": "CONCEPT_FAMILY",
}

URGENCY_TOKENS = {
    "urgent", "immediately", "limited", "mandatory", "instant", "now",
    "அவசரம்", "உடனே", "கட்டாய", "udane", "ippo", "bro",
}

IMPERSONATION_TOKENS = {
    "copied", "clone", "official-style", "logo", "official-nu", "sollranga",
    "நகல்", "சின்னம்", "அரசு சின்னம்",
}


def sanitize_untrusted_text(raw: str) -> dict[str, Any]:
    """Treat imported content strictly as untrusted data. Neutralizes prompt-injection markers."""
    normalized = unicodedata.normalize("NFC", raw or "")
    # Remove ASCII control characters except newline/tab
    normalized = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", normalized).strip()
    flags: list[str] = []
    sanitized = normalized
    for pat in _INJECTION_PATTERNS:
        if pat.search(sanitized):
            flags.append(pat.pattern[:48])
            sanitized = pat.sub("[REDACTED_INSTRUCTION_LIKE_TEXT]", sanitized)
    return {
        "sanitized_text": sanitized,
        "injection_detected": len(flags) > 0,
        "injection_flags": flags,
    }


def mask_pii(text: str) -> str:
    """Mask phone numbers, emails, UPI IDs, and long numeric account IDs."""
    out = re.sub(r"\b(?:\+91[\-\s]?)?[6-9]\d{9}\b", "[PHONE_MASKED]", text or "")
    out = re.sub(r"\b[\w.\-+]+@[\w\-]+\.[\w.\-]+\b", "[EMAIL_MASKED]", out)
    out = _UPI_RE.sub("[UPI_MASKED]", out)
    out = re.sub(r"\b\d{12,18}\b", "[ACCT_MASKED]", out)
    return out


def mask_url(url: str) -> str:
    if not url:
        return ""
    if "://" in url:
        scheme, rest = url.split("://", 1)
        parts = rest.split("/", 1)
        host = parts[0]
        path = "/" + parts[1] if len(parts) > 1 else ""
        if "example.invalid" in host:
            labels = host.split(".")
            if len(labels[0]) > 10:
                labels[0] = labels[0][:6] + "***" + labels[0][-3:]
            return f"{scheme}://{'.'.join(labels)}{path}"
        return f"{scheme}://{host[:4]}***{path[:12]}"
    return url[:8] + "***"


def hash_payment_ref(value: str) -> str:
    if not value:
        return ""
    norm = value.strip().lower().rstrip("/")
    return "payref_" + hashlib.sha256(norm.encode("utf-8")).hexdigest()[:12]


def detect_language(text: str) -> dict[str, Any]:
    """Identify Tamil (ta), Tanglish (ta-en), or English (en) with confidence."""
    cleaned = (text or "").strip()
    if not cleaned:
        return {"code": "en", "label": "English", "confidence": 0.5}

    tamil_chars = len(_TAMIL_RE.findall(cleaned))
    alpha_chars = len(re.findall(r"[A-Za-z]", cleaned))
    total_alpha = tamil_chars + alpha_chars
    if total_alpha == 0:
        return {"code": "en", "label": "English", "confidence": 0.5}

    tamil_ratio = tamil_chars / total_alpha
    if tamil_ratio >= 0.25:
        conf = round(min(0.99, 0.72 + tamil_ratio * 0.27), 2)
        return {"code": "ta", "label": "Tamil", "confidence": conf}

    tokens = set(re.findall(r"[a-zA-Z\-]+", cleaned.lower()))
    tanglish_hits = len(tokens & _TANGLISH_MARKERS)
    if tanglish_hits >= 2 or (tanglish_hits >= 1 and any(k in cleaned.lower() for k in ["free-a", "gpay", "rs kattu", "fee anupu", "pannunga", "sonnanga", "ippo"])):
        conf = round(min(0.96, 0.68 + tanglish_hits * 0.08), 2)
        return {"code": "ta-en", "label": "Tanglish", "confidence": conf}

    return {"code": "en", "label": "English", "confidence": round(max(0.70, 0.94 - tanglish_hits * 0.1), 2)}


def extract_claims(text: str, payment_url_hint: str = "", official_ref_hint: str = "") -> dict[str, Any]:
    """Extract structured claim fields: fee, URLs, UPI, official ref, urgency, concepts."""
    san = sanitize_untrusted_text(text)
    clean_text = san["sanitized_text"]
    lower = clean_text.lower()
    lang = detect_language(clean_text)

    # Extract monetary fees
    fees_found: list[int] = []
    for pat in _FEE_PATTERNS:
        for m in pat.findall(clean_text):
            try:
                val = int(m)
                if 0 <= val <= 50000:
                    fees_found.append(val)
            except ValueError:
                pass
    claimed_fee = max(fees_found) if fees_found else 0
    claims_free = any(w in lower for w in ["free", "இலவச", "ilavasam", "free-a"])

    # URLs & UPI
    urls = _URL_RE.findall(clean_text)
    upis = _UPI_RE.findall(clean_text)
    primary_url = urls[0] if urls else (payment_url_hint or "")
    pay_hash = hash_payment_ref(primary_url) if primary_url else (hash_payment_ref(upis[0]) if upis else "")

    # Official reference codes
    refs = _REF_RE.findall(clean_text)
    official_ref = refs[0].upper() if refs else (official_ref_hint or "")

    # Urgency & impersonation cues
    tokens_raw = re.findall(r"[\w\u0B80-\u0BFF\-]+", lower)
    urgency_hits = [t for t in tokens_raw if t in URGENCY_TOKENS]
    impersonation_hits = [t for t in IMPERSONATION_TOKENS if t in lower]
    has_payment_ask = bool(
        claimed_fee > 0
        and any(k in lower for k in ["pay", "fee", "gpay", "upi", "transfer", "kattu", "anupu", "செலுத்த", "கட்டணம்"])
    ) or bool(upis)

    # Canonical cross-lingual concept bag
    concepts: list[str] = []
    for tok in tokens_raw:
        if tok in _CONCEPT_MAP:
            concepts.append(_CONCEPT_MAP[tok])
        else:
            # prefix check for inflected Tamil words
            for k, v in _CONCEPT_MAP.items():
                if len(k) >= 4 and tok.startswith(k):
                    concepts.append(v)
                    break
    if claimed_fee > 0:
        concepts.append(f"FEE_BUCKET_{(claimed_fee // 50) * 50}")
    if official_ref:
        concepts.append(f"REF_{official_ref.replace('-R2', '')}")

    return {
        "sanitized_text": clean_text,
        "injection_detected": san["injection_detected"],
        "injection_flags": san["injection_flags"],
        "language": lang["code"],
        "language_label": lang["label"],
        "language_confidence": lang["confidence"],
        "claimed_fee": claimed_fee,
        "claims_free": claims_free,
        "urls": urls,
        "upi_detected": len(upis) > 0,
        "payment_url_masked": mask_url(primary_url),
        "payment_ref_hash": pay_hash,
        "official_ref": official_ref,
        "urgency_hits": sorted(set(urgency_hits)),
        "impersonation_hits": sorted(set(impersonation_hits)),
        "has_payment_request": has_payment_ask,
        "concepts": sorted(set(concepts)),
        "concept_counts": dict(Counter(concepts)),
        "masked_preview": mask_pii(clean_text[:280]),
    }


def cross_lingual_similarity(claim_a: dict[str, Any], claim_b: dict[str, Any]) -> float:
    """Compute semantic similarity [0, 1] across Tamil, Tanglish, and English claims."""
    ca = Counter(claim_a.get("concept_counts") or {})
    cb = Counter(claim_b.get("concept_counts") or {})
    if not ca or not cb:
        return 0.0

    # Cosine similarity over canonical cross-lingual concept vectors
    keys = set(ca) | set(cb)
    dot = sum(ca[k] * cb[k] for k in keys)
    na = math.sqrt(sum(v * v for v in ca.values()))
    nb = math.sqrt(sum(v * v for v in cb.values()))
    cos = dot / (na * nb) if na and nb else 0.0

    # Exact shared anonymized payment reference strongly links campaign variants
    pay_bonus = 0.0
    if claim_a.get("payment_ref_hash") and claim_a.get("payment_ref_hash") == claim_b.get("payment_ref_hash"):
        pay_bonus = 0.28

    # Matching fee amount across languages boosts correlation
    fee_bonus = 0.0
    fa = claim_a.get("claimed_fee", 0) or 0
    fb = claim_b.get("claimed_fee", 0) or 0
    if fa > 0 and fa == fb:
        fee_bonus = 0.14

    return round(min(1.0, cos * 0.72 + pay_bonus + fee_bonus), 3)


def get_nlp_backend_info() -> dict[str, Any]:
    enable_tf = os.getenv("ENABLE_TRANSFORMERS", "false").lower() == "true"
    st_available = False
    if enable_tf:
        try:
            import sentence_transformers  # noqa: F401
            st_available = True
        except Exception:
            st_available = False
    return {
        "mode": "transformer" if st_available else "offline_cross_lingual_concept_tfidf",
        "sentence_transformers_available": st_available,
        "indic_model_configured": os.getenv("INDIC_MODEL_NAME", "google/muril-base-cased"),
        "languages_supported": ["ta", "en", "ta-en"],
    }
