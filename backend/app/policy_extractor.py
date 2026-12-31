"""Rule-based and regex policy extractor that never invents missing values."""

import re
from typing import Any, Dict, List, Optional, Tuple


KNOWN_INSURERS = [
    "Star Health",
    "HDFC ERGO",
    "ICICI Lombard",
    "Niva Bupa",
    "Max Bupa",
    "Care Health",
    "Religare",
    "Bajaj Allianz",
    "Tata AIG",
    "SBI General",
    "New India Assurance",
    "United India Insurance",
    "National Insurance",
    "Oriental Insurance",
    "Aditya Birla Health",
    "ManipalCigna",
    "Acko",
    "Digit",
]

COMMON_EXCLUSIONS = [
    ("Cosmetic / Aesthetic Surgery", r"\b(cosmetic|aesthetic|plastic surgery|beautification)\b"),
    ("Dental Treatment (Non-Accidental)", r"\b(dental\s+treatment|dental\s+care|orthodontic)\b"),
    ("Infertility / IVF / Assisted Reproduction", r"\b(infertility|ivf|assisted reproduction|sterility)\b"),
    ("Self-Inflicted Injury / Suicide", r"\b(self[- ]inflicted|suicide|intentional self[- ]injury)\b"),
    ("Substance / Alcohol Abuse", r"\b(alcohol|intoxicant|substance abuse|drug abuse)\b"),
    ("War / Nuclear Perils", r"\b(war|invasion|nuclear|ionising radiation)\b"),
    ("Obesity / Weight Control", r"\b(obesity|weight\s+control|bariatric)\b"),
    ("Experimental / Unproven Treatment", r"\b(experimental|unproven\s+treatment|investigational)\b"),
    ("Congenital External Anomalies", r"\b(congenital\s+external)\b"),
]


def _parse_indian_amount(raw_num: str, unit: Optional[str] = None) -> Optional[float]:
    """Convert Indian currency strings (e.g., 5,00,000 or 5 Lakh) to float."""
    cleaned = raw_num.replace(",", "").strip()
    try:
        val = float(cleaned)
    except ValueError:
        return None
    if unit:
        u = unit.lower()
        if "crore" in u or u == "cr":
            val *= 10_000_000
        elif "lakh" in u or "lac" in u:
            val *= 100_000
    return round(val, 2)


def _extract_amount(text: str, patterns: List[str]) -> Optional[float]:
    for pat in patterns:
        match = re.search(pat, text, re.IGNORECASE)
        if match:
            num = match.group(1)
            unit = match.group(2) if match.lastindex and match.lastindex >= 2 else None
            parsed = _parse_indian_amount(num, unit)
            if parsed is not None and parsed > 0:
                return parsed
    return None


def _extract_int(text: str, patterns: List[str], multiplier: int = 1) -> Optional[int]:
    for pat in patterns:
        match = re.search(pat, text, re.IGNORECASE)
        if match:
            try:
                val = int(float(match.group(1)))
                return val * multiplier
            except ValueError:
                continue
    return None


def extract_policy_fields(raw_text: str) -> Tuple[Dict[str, Any], List[str], Dict[str, str]]:
    """
    Extract policy fields from text.
    Any field that cannot be extracted confidently is returned as None and listed in unavailable_fields.
    """
    text = re.sub(r"[ \t]+", " ", raw_text)
    extracted: Dict[str, Any] = {}
    unavailable: List[str] = []
    notes: Dict[str, str] = {}

    # 1. Policyholder Name
    holder_match = re.search(
        r"(?:Policyholder|Insured\s+Name|Proposer\s+Name|Name\s+of\s+Insured)\s*[:\-]\s*([A-Za-z][A-Za-z .]{2,50})",
        text,
        re.IGNORECASE,
    )
    if holder_match:
        extracted["policyholder_name"] = holder_match.group(1).strip().split("\n")[0]
        notes["policyholder_name"] = "Extracted from policy header."
    else:
        extracted["policyholder_name"] = None
        unavailable.append("policyholder_name")
        notes["policyholder_name"] = "Not found in document; optional or enter manually."

    # 2. Insurer Name
    insurer = None
    for known in KNOWN_INSURERS:
        if re.search(rf"\b{re.escape(known)}\b", text, re.IGNORECASE):
            insurer = known
            break
    if not insurer:
        ins_match = re.search(r"(?:Insurer|Insurance\s+Company)\s*[:\-]\s*([A-Za-z0-9 &.,]{3,60})", text, re.IGNORECASE)
        if ins_match:
            insurer = ins_match.group(1).strip().split("\n")[0]
    extracted["insurer_name"] = insurer
    if insurer:
        notes["insurer_name"] = "Matched insurer name in document."
    else:
        unavailable.append("insurer_name")
        notes["insurer_name"] = "Could not identify insurer; please enter manually."

    # 3. Policy Name
    pname_match = re.search(
        r"(?:Policy\s+Name|Plan\s+Name|Product\s+Name)\s*[:\-]\s*([A-Za-z0-9 \-&()]{3,70})",
        text,
        re.IGNORECASE,
    )
    if pname_match:
        extracted["policy_name"] = pname_match.group(1).strip().split("\n")[0]
        notes["policy_name"] = "Extracted from policy plan label."
    else:
        extracted["policy_name"] = None
        unavailable.append("policy_name")
        notes["policy_name"] = "Policy/plan name not explicitly labeled; please enter manually."

    # 4. Policy Number
    pnum_match = re.search(
        r"(?:Policy\s+(?:No|Number)|Certificate\s+No)\s*[:\-.]?\s*([A-Z0-9/\-]{5,30})",
        text,
        re.IGNORECASE,
    )
    if pnum_match:
        extracted["policy_number"] = pnum_match.group(1).strip()
        notes["policy_number"] = "Extracted policy number."
    else:
        extracted["policy_number"] = None
        unavailable.append("policy_number")
        notes["policy_number"] = "Policy number not found."

    # 5. Sum Insured
    sum_insured = _extract_amount(
        text,
        [
            r"Sum\s+Insured\s*[:\-]?\s*(?:Rs\.?|INR|₹)?\s*([\d,]+(?:\.\d+)?)\s*(Lakhs?|Lacs?|Crores?|Cr)?",
            r"(?:Coverage|Cover\s+Amount)\s*[:\-]?\s*(?:Rs\.?|INR|₹)\s*([\d,]+(?:\.\d+)?)\s*(Lakhs?|Lacs?|Crores?|Cr)?",
        ],
    )
    extracted["sum_insured"] = sum_insured
    if sum_insured is not None:
        notes["sum_insured"] = "Extracted Sum Insured."
    else:
        unavailable.append("sum_insured")
        notes["sum_insured"] = "Sum Insured not found confidently; manual entry required."

    # 6. Room Rent Limit (per day INR or % of Sum Insured)
    room_per_day = _extract_amount(
        text,
        [
            r"Room\s+Rent(?:\s+Limit)?\s*[:\-]?\s*(?:Up\s+to\s*)?(?:Rs\.?|INR|₹)\s*([\d,]+(?:\.\d+)?)\s*(?:per\s+day|/day)?",
        ],
    )
    room_pct_match = re.search(
        r"Room\s+Rent(?:\s+Limit)?\s*[:\-]?\s*(?:Up\s+to\s*)?(\d+(?:\.\d+)?)\s*%\s*of\s*Sum\s+Insured",
        text,
        re.IGNORECASE,
    )
    room_pct = float(room_pct_match.group(1)) if room_pct_match else None
    if room_per_day is None and room_pct is not None and sum_insured is not None:
        room_per_day = round((room_pct / 100.0) * sum_insured, 2)

    extracted["room_rent_limit_per_day"] = room_per_day
    extracted["room_rent_limit_percent"] = room_pct
    if room_per_day is not None or room_pct is not None:
        notes["room_rent_limit_per_day"] = "Extracted room rent limit."
    else:
        unavailable.append("room_rent_limit_per_day")
        notes["room_rent_limit_per_day"] = "Room rent limit not found; verify if Single Private AC or At Actuals."

    # 7. ICU Limit
    icu_per_day = _extract_amount(
        text,
        [
            r"ICU(?:\s+Charges|\s+Limit)?\s*[:\-]?\s*(?:Up\s+to\s*)?(?:Rs\.?|INR|₹)\s*([\d,]+(?:\.\d+)?)\s*(?:per\s+day|/day)?",
        ],
    )
    icu_pct_match = re.search(
        r"ICU(?:\s+Charges|\s+Limit)?\s*[:\-]?\s*(?:Up\s+to\s*)?(\d+(?:\.\d+)?)\s*%\s*of\s*Sum\s+Insured",
        text,
        re.IGNORECASE,
    )
    if icu_per_day is None and icu_pct_match and sum_insured is not None:
        icu_per_day = round((float(icu_pct_match.group(1)) / 100.0) * sum_insured, 2)

    extracted["icu_limit_per_day"] = icu_per_day
    if icu_per_day is not None:
        notes["icu_limit_per_day"] = "Extracted ICU daily limit."
    else:
        unavailable.append("icu_limit_per_day")
        notes["icu_limit_per_day"] = "ICU limit not explicitly stated; enter manually if capped."

    # 8. Initial Waiting Period (days)
    waiting_days = _extract_int(
        text,
        [
            r"(?:Initial\s+)?Waiting\s+Period\s*[:\-]?\s*(\d+)\s*days?",
            r"(\d+)\s*days?\s+(?:initial\s+)?waiting\s+period",
        ],
    )
    extracted["waiting_period_days"] = waiting_days
    if waiting_days is not None:
        notes["waiting_period_days"] = "Extracted initial waiting period."
    else:
        unavailable.append("waiting_period_days")
        notes["waiting_period_days"] = "Initial waiting period not found; enter manually."

    # 9. Pre-Existing Disease (PED) Waiting Period (months)
    ped_months = _extract_int(
        text,
        [
            r"(?:Pre[- ]Existing\s+Disease|PED)\s+(?:Waiting\s+Period)?\s*[:\-]?\s*(\d+)\s*months?",
            r"(?:Pre[- ]Existing\s+Disease|PED)[^.\n]{0,40}(\d+)\s*months?",
        ],
    )
    if ped_months is None:
        ped_years = _extract_int(
            text,
            [
                r"(?:Pre[- ]Existing\s+Disease|PED)\s+(?:Waiting\s+Period)?\s*[:\-]?\s*(\d+)\s*years?",
                r"(?:Pre[- ]Existing\s+Disease|PED)[^.\n]{0,40}(\d+)\s*years?",
            ],
            multiplier=12,
        )
        ped_months = ped_years
    extracted["ped_waiting_period_months"] = ped_months
    if ped_months is not None:
        notes["ped_waiting_period_months"] = "Extracted PED waiting period."
    else:
        unavailable.append("ped_waiting_period_months")
        notes["ped_waiting_period_months"] = "PED waiting period not found; enter manually."

    # 10. Co-payment %
    copay_match = re.search(
        r"(?:Co[- ]?payment|Co[- ]?pay)\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*%",
        text,
        re.IGNORECASE,
    )
    if copay_match:
        extracted["co_payment_percent"] = float(copay_match.group(1))
        notes["co_payment_percent"] = "Extracted co-payment percentage."
    else:
        extracted["co_payment_percent"] = None
        unavailable.append("co_payment_percent")
        notes["co_payment_percent"] = "Co-payment percentage not found; enter 0 if none."

    # 11. Deductible
    deductible = _extract_amount(
        text,
        [
            r"Deductible\s*[:\-]?\s*(?:Rs\.?|INR|₹)\s*([\d,]+(?:\.\d+)?)\s*(Lakhs?|Lacs?)?",
        ],
    )
    extracted["deductible_amount"] = deductible
    if deductible is not None:
        notes["deductible_amount"] = "Extracted policy deductible."
    else:
        unavailable.append("deductible_amount")
        notes["deductible_amount"] = "Deductible not found; enter 0 if not applicable."

    # 12. Pre & Post Hospitalization Days
    pre_days = _extract_int(text, [r"Pre[- ]hospitali[sz]ation\s*[:\-]?\s*(\d+)\s*days?"])
    post_days = _extract_int(text, [r"Post[- ]hospitali[sz]ation\s*[:\-]?\s*(\d+)\s*days?"])
    extracted["pre_hospitalization_days"] = pre_days
    extracted["post_hospitalization_days"] = post_days
    if pre_days is None:
        unavailable.append("pre_hospitalization_days")
        notes["pre_hospitalization_days"] = "Pre-hospitalization days not found."
    if post_days is None:
        unavailable.append("post_hospitalization_days")
        notes["post_hospitalization_days"] = "Post-hospitalization days not found."

    # 13. Exclusions
    found_exclusions = [label for label, pat in COMMON_EXCLUSIONS if re.search(pat, text, re.IGNORECASE)]
    extracted["exclusions"] = found_exclusions
    notes["exclusions"] = (
        f"Detected {len(found_exclusions)} common exclusion clause(s)."
        if found_exclusions
        else "No standard exclusion keywords matched; review policy exclusions manually."
    )

    # 14. Sub-limits
    sub_limits: Dict[str, float] = {}
    cataract_limit = _extract_amount(
        text, [r"Cataract[^.\n]{0,40}(?:Rs\.?|INR|₹)\s*([\d,]+(?:\.\d+)?)\s*(Lakhs?|Lacs?)?"]
    )
    if cataract_limit:
        sub_limits["Cataract Surgery"] = cataract_limit
    maternity_limit = _extract_amount(
        text, [r"Maternity[^.\n]{0,40}(?:Rs\.?|INR|₹)\s*([\d,]+(?:\.\d+)?)\s*(Lakhs?|Lacs?)?"]
    )
    if maternity_limit:
        sub_limits["Maternity"] = maternity_limit
    extracted["sub_limits"] = sub_limits

    return extracted, unavailable, notes
