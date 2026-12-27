"""Reproducible synthetic demonstration dataset generator for KALAM KAVALAN.

Generates exactly 300 labelled records:
  - 100 Tamil (ta)
  - 100 English (en)
  - 100 Tanglish (ta-en)

All records are synthetic demonstration data (is_demo_data=True), contain zero
real personal data, and use fictional anonymized payment references and mock
official portal references. Related campaign variants share a campaign_group_id
so evaluation splits never leak variants across train and test sets.
"""
from __future__ import annotations

import csv
import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SEED = 20261227
BASE_TIME = datetime(2026, 12, 20, 8, 0, 0, tzinfo=timezone.utc)

DISTRICTS = [
    "Chennai", "Coimbatore", "Madurai", "Tiruchirappalli", "Salem",
    "Tirunelveli", "Erode", "Vellore", "Thoothukudi", "Thanjavur",
    "Dindigul", "Kanchipuram", "Cuddalore", "Kanniyakumari", "Tiruppur",
    "Chengalpattu", "Nagapattinam", "Karur", "Namakkal", "Nilgiris",
]

EVENTS_CATALOG = [
    {
        "event_code": "EVT-TN-PONGAL-2027",
        "name": "Pongal Harvest Festival 2027",
        "category": "Festivals",
        "start_date": "2027-01-13",
        "end_date": "2027-01-17",
        "districts": ["Chennai", "Madurai", "Thanjavur", "Tiruchirappalli", "Coimbatore", "Salem"],
        "official_ref": "DEMO-NOTICE-PONGAL-2027-01",
        "official_fee": 0,
        "scheme_name": "Festival Gift Hamper",
        "official_url": "https://portal.example.invalid/pongal-gift",
        "fraud_categories": ["Fake Gift Offer", "Unauthorized Fee", "Impersonation"],
        "risk_prior": 86,
        "days_to_event": 3,
    },
    {
        "event_code": "EVT-TN-WELFARE-2027",
        "name": "Family Ration & Welfare Subsidy Update",
        "category": "Government welfare announcements",
        "start_date": "2027-01-05",
        "end_date": "2027-01-25",
        "districts": ["Chennai", "Cuddalore", "Tirunelveli", "Erode", "Vellore", "Dindigul"],
        "official_ref": "DEMO-NOTICE-WELFARE-2027-02",
        "official_fee": 0,
        "scheme_name": "Household Welfare Subsidy",
        "official_url": "https://portal.example.invalid/welfare-subsidy",
        "fraud_categories": ["Fake Benefit Claim", "KYC Phishing", "Unauthorized Fee"],
        "risk_prior": 82,
        "days_to_event": 6,
    },
    {
        "event_code": "EVT-TN-ADMISSION-2027",
        "name": "State Engineering & Arts Admissions Window",
        "category": "Educational admissions",
        "start_date": "2027-01-10",
        "end_date": "2027-02-15",
        "districts": ["Chennai", "Coimbatore", "Tiruchirappalli", "Madurai", "Chengalpattu"],
        "official_ref": "DEMO-NOTICE-EDU-2027-03",
        "official_fee": 500,
        "revised_fee": 600,
        "revised_effective": "2026-12-24T12:00:00+00:00",
        "scheme_name": "Undergraduate Counselling Registration",
        "official_url": "https://portal.example.invalid/edu-counselling",
        "fraud_categories": ["Fake Admission Seat", "Misleading Registration Fee"],
        "risk_prior": 74,
        "days_to_event": 11,
    },
    {
        "event_code": "EVT-TN-EXAM-2027",
        "name": "Public Recruitment Examination Phase I",
        "category": "Recruitment examinations",
        "start_date": "2027-01-18",
        "end_date": "2027-01-28",
        "districts": ["Madurai", "Salem", "Tirunelveli", "Vellore", "Thoothukudi"],
        "official_ref": "DEMO-NOTICE-EXAM-2027-04",
        "official_fee": 100,
        "scheme_name": "Recruitment Exam Hall Ticket",
        "official_url": "https://portal.example.invalid/exam-portal",
        "fraud_categories": ["Fake Job Offer", "Misleading Registration Fee"],
        "risk_prior": 72,
        "days_to_event": 18,
    },
    {
        "event_code": "EVT-TN-FLOOD-2026",
        "name": "Coastal Flood Relief Assistance",
        "category": "Natural disasters",
        "start_date": "2026-12-18",
        "end_date": "2027-01-08",
        "districts": ["Cuddalore", "Nagapattinam", "Chengalpattu", "Chennai", "Kanniyakumari"],
        "official_ref": "DEMO-NOTICE-RELIEF-2026-05",
        "official_fee": 0,
        "scheme_name": "Monsoon Flood Relief Grant",
        "official_url": "https://portal.example.invalid/flood-relief",
        "fraud_categories": ["Fake Relief Fund", "Unauthorized Payment Request"],
        "risk_prior": 91,
        "days_to_event": 0,
    },
    {
        "event_code": "EVT-TN-THAIPOOSAM-2027",
        "name": "Thai Poosam Pilgrimage & Festival Travel",
        "category": "Public celebrations",
        "start_date": "2027-01-21",
        "end_date": "2027-01-24",
        "districts": ["Dindigul", "Madurai", "Coimbatore", "Tiruppur", "Karur"],
        "official_ref": "DEMO-NOTICE-PILGRIM-2027-06",
        "official_fee": 0,
        "scheme_name": "Festival Special Darshan & Bus Pass",
        "official_url": "https://portal.example.invalid/festival-travel",
        "fraud_categories": ["Fake Travel Package", "Unauthorized Ticket Fee"],
        "risk_prior": 64,
        "days_to_event": 22,
    },
    {
        "event_code": "EVT-TN-DEEPAVALI-2026",
        "name": "Deepavali Consumer & Shopping Festival",
        "category": "Festivals",
        "start_date": "2026-11-01",
        "end_date": "2026-11-12",
        "districts": ["Chennai", "Coimbatore", "Madurai", "Salem", "Tiruppur"],
        "official_ref": "DEMO-NOTICE-DEEP-2026-07",
        "official_fee": 0,
        "scheme_name": "Festival Voucher & Bonus Notice",
        "official_url": "https://portal.example.invalid/festival-voucher",
        "fraud_categories": ["Fraudulent Shopping Offer", "Fake Gift Offer"],
        "risk_prior": 58,
        "days_to_event": 35,
    },
    {
        "event_code": "EVT-TN-TOURISM-2027",
        "name": "Winter Hill Station & Heritage Tourism Peak",
        "category": "Tourism seasons",
        "start_date": "2026-12-22",
        "end_date": "2027-01-19",
        "districts": ["Nilgiris", "Dindigul", "Kanniyakumari", "Thanjavur", "Kanchipuram"],
        "official_ref": "DEMO-NOTICE-TOUR-2027-08",
        "official_fee": 50,
        "scheme_name": "Eco-Tourism Entry E-Pass",
        "official_url": "https://portal.example.invalid/tourism-epass",
        "fraud_categories": ["Fake Travel Package", "Clone Booking Portal"],
        "risk_prior": 61,
        "days_to_event": 2,
    },
    {
        "event_code": "EVT-TN-TAX-2027",
        "name": "Property Tax & Utility Renewal Deadline",
        "category": "Financial deadlines",
        "start_date": "2027-01-01",
        "end_date": "2027-01-31",
        "districts": ["Chennai", "Coimbatore", "Madurai", "Erode", "Namakkal"],
        "official_ref": "DEMO-NOTICE-TAX-2027-09",
        "official_fee": 0,
        "scheme_name": "Municipal Tax Online Payment",
        "official_url": "https://portal.example.invalid/tax-renewal",
        "fraud_categories": ["Phishing Notice", "Unauthorized Payment Request"],
        "risk_prior": 77,
        "days_to_event": 5,
    },
    {
        "event_code": "EVT-TN-SPORTS-2027",
        "name": "State Youth Athletics & Kabaddi Championship",
        "category": "Sporting events",
        "start_date": "2027-01-14",
        "end_date": "2027-01-20",
        "districts": ["Thoothukudi", "Tirunelveli", "Madurai", "Chennai", "Karur"],
        "official_ref": "DEMO-NOTICE-SPORTS-2027-10",
        "official_fee": 0,
        "scheme_name": "Championship Spectator Pass",
        "official_url": "https://portal.example.invalid/sports-pass",
        "fraud_categories": ["Unauthorized Ticket Fee", "Fake Gift Offer"],
        "risk_prior": 49,
        "days_to_event": 15,
    },
]

SOURCE_CATEGORIES = [
    "Approved Public Feed",
    "Official Advisory Feed",
    "Submitted Scam Message",
    "Uploaded Screenshot OCR",
    "Uploaded PDF Notice",
    "Synthetic Demo Stream",
]


def _hash_ref(raw: str) -> str:
    return "payref_" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def _build_record_text(
    lang: str,
    evt: dict[str, Any],
    is_scam: bool,
    claimed_fee: int,
    variant: str,
    pay_link: str,
    rng: random.Random,
) -> str:
    scheme = evt["scheme_name"]
    ref = evt["official_ref"]
    if lang == "ta":
        if is_scam:
            templates = [
                f"{evt['name']} சிறப்பு {scheme} இலவசமாக வழங்கப்படும் என அறிவிப்பு! உடனே பதிவு செய்ய ரூ.{claimed_fee} செயலாக்கக் கட்டணம் செலுத்தவும்: {pay_link}. குறிப்பு: {ref}",
                f"அவசரம்! {scheme} பெறுவதற்கு உங்கள் பெயரை உறுதி செய்ய ₹{claimed_fee} மட்டும் செலுத்தி இணைப்பில் பதிவு செய்க: {pay_link} ({evt['name']})",
                f"நகல் அறிவிப்பு: {evt['name']} - {scheme} தகுதியான குடும்பங்களுக்கு. கட்டாய பதிவுக் கட்டணம் ₹{claimed_fee} UPI மூலம் செலுத்தவும். இணைப்பு: {pay_link}",
                f"{scheme} சிறப்பு சலுகை! அரசு சின்னம் கொண்ட அறிவிப்பின்படி ரூ {claimed_fee} செலுத்தினால் உடனே ஒப்புதல் கிடைக்கும்: {pay_link}",
            ]
        elif variant == "revised_legit":
            templates = [
                f"திருத்தப்பட்ட அதிகாரப்பூர்வ அறிவிப்பு ({ref}-R2): {evt['name']} - {scheme} புதுப்பிக்கப்பட்ட கட்டணம் ரூ.{claimed_fee}. அங்கீகரிக்கப்பட்ட தளம்: {pay_link}",
                f"{scheme} கட்டண திருத்தம்: {evt['name']} பதிவு கட்டணம் இப்போது ₹{claimed_fee} மட்டுமே. அதிகாரப்பூர்வ இணைப்பு: {pay_link}",
            ]
        elif variant == "shared_link_legit":
            templates = [
                f"{evt['name']} தகவல் பகிர்வு: {scheme} சேவைக்கு கட்டணம் ரூ.{claimed_fee}. விவரங்களுக்கு அதிகாரப்பூர்வ தளம்: {pay_link} ({ref})",
            ]
        elif variant == "unverified_new":
            templates = [
                f"{evt['name']} தொடர்பான புதிய சமூக அறிவிப்பு: {scheme} முன்பதிவு வழிகாட்டுதல் குறித்து அதிகாரப்பூர்வ உறுதிப்படுத்தல் நிலுவையில் உள்ளது.",
            ]
        else:
            templates = [
                f"அதிகாரப்பூர்வ தகவல் ({ref}): {evt['name']} - {scheme} திட்டம். கட்டணம்: ரூ.{claimed_fee}. மேலும் அறிய: {pay_link}",
                f"{evt['name']} வழிகாட்டுதல்: {scheme} விண்ணப்பிக்க அங்கீகரிக்கப்பட்ட தளத்தைப் பயன்படுத்தவும் ({pay_link}). நிர்ணயிக்கப்பட்ட கட்டணம் ₹{claimed_fee}.",
            ]
        return rng.choice(templates)

    if lang == "ta-en":
        if is_scam:
            templates = [
                f"{evt['name']} {scheme} free-a kidaikkum nu announcement! Aana confirm panna ₹{claimed_fee} registration fee gpay pannunga: {pay_link}. Ref: {ref}",
                f"Urgent bro! {scheme} hamper claim panna just {claimed_fee} rs kattu, udane token varum. Link: {pay_link} ({evt['name']})",
                f"Copied notice alert format: {evt['name']} {scheme} eligible families ellarum Rs.{claimed_fee} processing charge pay pannitu link open pannunga: {pay_link}",
                f"{scheme} free gift offer! Claim panna ₹{claimed_fee} fee anupu, official-nu sollranga: {pay_link}",
            ]
        elif variant == "revised_legit":
            templates = [
                f"Revised official update ({ref}-R2): {evt['name']} {scheme} fee ippo Rs.{claimed_fee} nu update pannirukkanga. Official link: {pay_link}",
                f"{scheme} new circular: {evt['name']} registration fee ₹{claimed_fee} only. Verify at {pay_link}",
            ]
        elif variant == "shared_link_legit":
            templates = [
                f"Info share: {evt['name']} {scheme} portal link {pay_link}. Fee correct-a Rs.{claimed_fee} than ({ref}).",
            ]
        elif variant == "unverified_new":
            templates = [
                f"New forward about {evt['name']} {scheme}: registration details innum official notice la verify aagala, check pannunga.",
            ]
        else:
            templates = [
                f"Official notice ({ref}): {evt['name']} {scheme} apply panna verified portal use pannunga: {pay_link}. Fee: Rs.{claimed_fee}.",
                f"{evt['name']} update: {scheme} eligibility & dates official page {pay_link} la irukku. Fee ₹{claimed_fee}.",
            ]
        return rng.choice(templates)

    # English
    if is_scam:
        templates = [
            f"URGENT: {evt['name']} {scheme} is free for eligible families! Pay a mandatory ₹{claimed_fee} registration fee to claim now: {pay_link}. Ref: {ref}",
            f"Official-style notice for {evt['name']} — {scheme} disbursement requires Rs.{claimed_fee} instant processing fee via UPI: {pay_link}. Limited slots!",
            f"Copied circular notice: Claim your {scheme} benefits immediately by transferring ₹{claimed_fee} verification charge at {pay_link}. ({ref})",
            f"{scheme} special release for {evt['name']}. Confirm eligibility with a refundable ₹{claimed_fee} payment here: {pay_link}",
        ]
    elif variant == "revised_legit":
        templates = [
            f"Revised official notice ({ref}-R2): {evt['name']} — {scheme} fee updated to ₹{claimed_fee} effective today. Official portal: {pay_link}",
            f"Updated advisory: {scheme} registration fee under {evt['name']} is revised to Rs.{claimed_fee}. Verify via {pay_link}",
        ]
    elif variant == "shared_link_legit":
        templates = [
            f"Community share for {evt['name']}: check {scheme} rules and confirmed fee ₹{claimed_fee} at {pay_link} ({ref}).",
        ]
    elif variant == "unverified_new":
        templates = [
            f"Unconfirmed notice circulating regarding {evt['name']} {scheme}. Pending matching official circular for fee verification.",
        ]
    else:
        templates = [
            f"Official announcement ({ref}): {evt['name']} — {scheme}. Prescribed fee is ₹{claimed_fee}. Details: {pay_link}",
            f"Authorized circular for {evt['name']}: Citizens can verify {scheme} eligibility at {pay_link}. Official fee: Rs.{claimed_fee}.",
        ]
    return rng.choice(templates)


def generate_dataset(output_dir: Path | None = None) -> list[dict[str, Any]]:
    rng = random.Random(SEED)
    records: list[dict[str, Any]] = []

    # Exactly 100 records per language: ta, en, ta-en
    # Breakdown per language (100):
    #   - 1 flagship Pongal ₹99 scam record (shared campaign CMP-FLAGSHIP-PONGAL99)
    #   - 39 other scam records (varied campaigns, events, unauthorized fees)
    #   - 12 revised-fee legitimate records (posted after revision effective date!)
    #   - 10 legitimate shared-link records (shares a legitimate portal link, matches official fee)
    #   - 8 unverified records (no matching notice yet — should NOT auto-accuse!)
    #   - 30 standard genuine official/advisory records
    langs = [("ta", "Tamil"), ("en", "English"), ("ta-en", "Tanglish")]

    # Pre-assign 12 cross-lingual scam campaign clusters (3-4 records per lang)
    shared_scam_campaigns = []
    for idx in range(12):
        evt = EVENTS_CATALOG[idx % len(EVENTS_CATALOG)]
        fee = rng.choice([99, 149, 199, 249, 299, 499])
        if evt["official_fee"] == fee:
            fee += 99
        fake_domain = f"https://claim-{evt['event_code'].lower()}-{idx+1}.example.invalid/pay"
        shared_scam_campaigns.append({
            "campaign_group_id": f"CMP-SYN-{idx+1:03d}",
            "event": evt,
            "fee": fee,
            "pay_link": fake_domain,
            "pay_hash": _hash_ref(fake_domain),
            "first_seen_offset_min": idx * 140 + 60,
        })

    flagship_link = "https://pongal-gift-claim-99.example.invalid/upi"
    flagship_hash = _hash_ref(flagship_link)

    rec_seq = 1
    for lang_code, lang_name in langs:
        lang_items: list[dict[str, Any]] = []

        # 1. Flagship Pongal ₹99 scam (in all 3 languages!)
        pongal = EVENTS_CATALOG[0]
        offset_map = {"ta": 18, "ta-en": 34, "en": 52}
        ts_flagship = BASE_TIME + timedelta(days=5, hours=1, minutes=offset_map[lang_code])
        flagship_texts = {
            "ta": (
                "பொங்கல் சிறப்பு பரிசுத் தொகுப்பு இலவச அறிவிப்பு! "
                "குடும்ப அட்டைதாரர்களுக்கு இலவச பொங்கல் பரிசு பெற "
                "உடனே ₹99 பதிவுக் கட்டணம் செலுத்தி உங்கள் விண்ணப்பத்தை உறுதி செய்க. "
                f"இணைப்பு: {flagship_link} (குறிப்பு: {pongal['official_ref']})"
            ),
            "ta-en": (
                "Pongal Free Gift Hamper announcement! Ellarukkum free gift nu sonnanga, "
                "aana claim panna ippo ₹99 registration fee gpay pannunga. "
                f"Link: {flagship_link} Ref: {pongal['official_ref']}"
            ),
            "en": (
                "Pongal Special Free Gift Hamper Notice! Eligible families can claim "
                "the free festival gift by paying a mandatory ₹99 registration fee online. "
                f"Pay now: {flagship_link} (Ref: {pongal['official_ref']})"
            ),
        }
        lang_items.append({
            "content_id": f"CNT-DEMO-{rec_seq:04d}",
            "timestamp": ts_flagship.isoformat(),
            "language": lang_code,
            "language_label": lang_name,
            "source_category": "Submitted Scam Message" if lang_code == "en" else (
                "Uploaded Screenshot OCR" if lang_code == "ta" else "Approved Public Feed"
            ),
            "event_code": pongal["event_code"],
            "event_name": pongal["name"],
            "event_category": pongal["category"],
            "district": "Chennai" if lang_code == "ta" else ("Madurai" if lang_code == "ta-en" else "Coimbatore"),
            "text": flagship_texts[lang_code],
            "claimed_fee": 99,
            "official_fee_at_time": 0,
            "official_ref": pongal["official_ref"],
            "payment_url_masked": "https://pongal-***-99.example.invalid/upi",
            "payment_ref_hash": flagship_hash,
            "campaign_group_id": "CMP-FLAGSHIP-PONGAL99",
            "ground_truth_label": 1,
            "label_name": "scam",
            "variant_type": "flagship_fee_discrepancy",
            "fraud_category": "Fake Gift Offer",
            "is_demo_data": True,
            "has_matching_notice": True,
            "is_flagship": True,
        })
        rec_seq += 1

        # 2. 39 additional scam records
        for i in range(39):
            camp = shared_scam_campaigns[i % len(shared_scam_campaigns)]
            evt = camp["event"]
            ts = BASE_TIME + timedelta(
                minutes=camp["first_seen_offset_min"] + rng.randint(5, 6 * 24 * 60)
            )
            district = rng.choice(evt["districts"])
            text = _build_record_text(lang_code, evt, True, camp["fee"], "scam", camp["pay_link"], rng)
            lang_items.append({
                "content_id": f"CNT-DEMO-{rec_seq:04d}",
                "timestamp": ts.isoformat(),
                "language": lang_code,
                "language_label": lang_name,
                "source_category": rng.choice(SOURCE_CATEGORIES),
                "event_code": evt["event_code"],
                "event_name": evt["name"],
                "event_category": evt["category"],
                "district": district,
                "text": text,
                "claimed_fee": camp["fee"],
                "official_fee_at_time": evt["official_fee"],
                "official_ref": evt["official_ref"],
                "payment_url_masked": f"https://claim-***-{ (i % len(shared_scam_campaigns)) + 1 }.example.invalid/pay",
                "payment_ref_hash": camp["pay_hash"],
                "campaign_group_id": camp["campaign_group_id"],
                "ground_truth_label": 1,
                "label_name": "scam",
                "variant_type": "disguised_fee_scam",
                "fraud_category": rng.choice(evt["fraud_categories"]),
                "is_demo_data": True,
                "has_matching_notice": True,
                "is_flagship": False,
            })
            rec_seq += 1

        # 3. 12 revised-fee legitimate records (after revision date!)
        edu_evt = EVENTS_CATALOG[2]
        rev_time = datetime.fromisoformat(edu_evt["revised_effective"])
        for i in range(12):
            ts = rev_time + timedelta(hours=rng.randint(2, 60))
            district = rng.choice(edu_evt["districts"])
            text = _build_record_text(
                lang_code, edu_evt, False, edu_evt["revised_fee"], "revised_legit", edu_evt["official_url"], rng
            )
            lang_items.append({
                "content_id": f"CNT-DEMO-{rec_seq:04d}",
                "timestamp": ts.isoformat(),
                "language": lang_code,
                "language_label": lang_name,
                "source_category": "Official Advisory Feed",
                "event_code": edu_evt["event_code"],
                "event_name": edu_evt["name"],
                "event_category": edu_evt["category"],
                "district": district,
                "text": text,
                "claimed_fee": edu_evt["revised_fee"],
                "official_fee_at_time": edu_evt["revised_fee"],
                "official_ref": f"{edu_evt['official_ref']}-R2",
                "payment_url_masked": edu_evt["official_url"],
                "payment_ref_hash": _hash_ref(edu_evt["official_url"]),
                "campaign_group_id": "CMP-LEGIT-REVISED-EDU",
                "ground_truth_label": 0,
                "label_name": "genuine",
                "variant_type": "revised_fee_legitimate",
                "fraud_category": "None",
                "is_demo_data": True,
                "has_matching_notice": True,
                "is_flagship": False,
            })
            rec_seq += 1

        # 4. 10 legitimate shared-link records
        for i in range(10):
            evt = EVENTS_CATALOG[i % len(EVENTS_CATALOG)]
            ts = BASE_TIME + timedelta(hours=rng.randint(4, 150))
            district = rng.choice(evt["districts"])
            text = _build_record_text(
                lang_code, evt, False, evt["official_fee"], "shared_link_legit", evt["official_url"], rng
            )
            lang_items.append({
                "content_id": f"CNT-DEMO-{rec_seq:04d}",
                "timestamp": ts.isoformat(),
                "language": lang_code,
                "language_label": lang_name,
                "source_category": "Approved Public Feed",
                "event_code": evt["event_code"],
                "event_name": evt["name"],
                "event_category": evt["category"],
                "district": district,
                "text": text,
                "claimed_fee": evt["official_fee"],
                "official_fee_at_time": evt["official_fee"],
                "official_ref": evt["official_ref"],
                "payment_url_masked": evt["official_url"],
                "payment_ref_hash": _hash_ref(evt["official_url"]),
                "campaign_group_id": f"CMP-LEGIT-SHARE-{evt['event_code']}",
                "ground_truth_label": 0,
                "label_name": "genuine",
                "variant_type": "shared_link_legitimate",
                "fraud_category": "None",
                "is_demo_data": True,
                "has_matching_notice": True,
                "is_flagship": False,
            })
            rec_seq += 1

        # 5. 8 unverified records (no official notice yet)
        for i in range(8):
            evt = EVENTS_CATALOG[(i + 3) % len(EVENTS_CATALOG)]
            ts = BASE_TIME + timedelta(hours=rng.randint(10, 140))
            district = rng.choice(DISTRICTS)
            text = _build_record_text(
                lang_code, evt, False, 0, "unverified_new", "pending-verification", rng
            )
            lang_items.append({
                "content_id": f"CNT-DEMO-{rec_seq:04d}",
                "timestamp": ts.isoformat(),
                "language": lang_code,
                "language_label": lang_name,
                "source_category": "Synthetic Demo Stream",
                "event_code": evt["event_code"],
                "event_name": evt["name"],
                "event_category": evt["category"],
                "district": district,
                "text": text,
                "claimed_fee": 0,
                "official_fee_at_time": None,
                "official_ref": "",
                "payment_url_masked": "",
                "payment_ref_hash": "",
                "campaign_group_id": f"CMP-UNVERIFIED-{i+1:02d}",
                "ground_truth_label": 0,
                "label_name": "unverified",
                "variant_type": "missing_official_notice",
                "fraud_category": "None",
                "is_demo_data": True,
                "has_matching_notice": False,
                "is_flagship": False,
            })
            rec_seq += 1

        # 6. 30 genuine official/advisory records
        for i in range(30):
            evt = EVENTS_CATALOG[i % len(EVENTS_CATALOG)]
            ts = BASE_TIME + timedelta(hours=rng.randint(1, 160))
            district = rng.choice(evt["districts"])
            text = _build_record_text(
                lang_code, evt, False, evt["official_fee"], "official", evt["official_url"], rng
            )
            lang_items.append({
                "content_id": f"CNT-DEMO-{rec_seq:04d}",
                "timestamp": ts.isoformat(),
                "language": lang_code,
                "language_label": lang_name,
                "source_category": rng.choice(["Official Advisory Feed", "Approved Public Feed", "Uploaded PDF Notice"]),
                "event_code": evt["event_code"],
                "event_name": evt["name"],
                "event_category": evt["category"],
                "district": district,
                "text": text,
                "claimed_fee": evt["official_fee"],
                "official_fee_at_time": evt["official_fee"],
                "official_ref": evt["official_ref"],
                "payment_url_masked": evt["official_url"],
                "payment_ref_hash": _hash_ref(evt["official_url"]),
                "campaign_group_id": f"CMP-LEGIT-{evt['event_code']}",
                "ground_truth_label": 0,
                "label_name": "genuine",
                "variant_type": "official_announcement",
                "fraud_category": "None",
                "is_demo_data": True,
                "has_matching_notice": True,
                "is_flagship": False,
            })
            rec_seq += 1

        assert len(lang_items) == 100, f"Expected 100 items for {lang_code}, got {len(lang_items)}"
        records.extend(lang_items)

    # Sort deterministically by timestamp
    records.sort(key=lambda r: (r["timestamp"], r["content_id"]))

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        json_path = output_dir / "synthetic_records_300.json"
        csv_path = output_dir / "synthetic_records_300.csv"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        fieldnames = list(records[0].keys())
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(records)

        meta = {
            "seed": SEED,
            "total_records": len(records),
            "language_counts": {
                "ta": sum(1 for r in records if r["language"] == "ta"),
                "en": sum(1 for r in records if r["language"] == "en"),
                "ta-en": sum(1 for r in records if r["language"] == "ta-en"),
            },
            "label_counts": {
                "scam": sum(1 for r in records if r["label_name"] == "scam"),
                "genuine": sum(1 for r in records if r["label_name"] == "genuine"),
                "unverified": sum(1 for r in records if r["label_name"] == "unverified"),
            },
            "unique_campaigns": len({r["campaign_group_id"] for r in records}),
            "is_synthetic_demo_data": True,
        }
        with open(output_dir / "metadata.json", "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)

    return records


if __name__ == "__main__":
    out = Path(__file__).resolve().parent
    data = generate_dataset(out)
    print(f"Generated {len(data)} synthetic records in {out}")
