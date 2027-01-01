"""
Accurate, page-aware rule-based policy extractor.
Never invents missing values or defaults to any specific insurer.
"""

import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple


# Canonical insurer name -> list of regex patterns (company names, abbreviations, wording)
INSURER_PATTERNS: List[Tuple[str, List[str]]] = [
    ("Star Health and Allied Insurance", [r"\bStar\s+Health(?:\s+and\s+Allied\s+Insurance)?\b"]),
    ("HDFC ERGO General Insurance", [r"\bHDFC\s+ERGO(?:\s+General\s+Insurance)?\b"]),
    ("Niva Bupa Health Insurance", [r"\bNiva\s+Bupa(?:\s+Health\s+Insurance)?\b", r"\bMax\s+Bupa\b"]),
    ("Care Health Insurance", [r"\bCare\s+Health(?:\s+Insurance)?\b", r"\bReligare\s+Health\b"]),
    ("ICICI Lombard General Insurance", [r"\bICICI\s+Lombard(?:\s+General\s+Insurance)?\b"]),
    ("Bajaj Allianz General Insurance", [r"\bBajaj\s+Allianz(?:\s+General\s+Insurance)?\b"]),
    ("New India Assurance", [r"\bNew\s+India\s+Assurance\b"]),
    ("IFFCO-TOKIO General Insurance", [r"\bIFFCO[\s\-]+TOKIO(?:\s+General\s+Insurance)?\b"]),
    ("Tata AIG General Insurance", [r"\bTata\s+AIG(?:\s+General\s+Insurance)?\b"]),
    ("SBI General Insurance", [r"\bSBI\s+General(?:\s+Insurance)?\b"]),
    ("Aditya Birla Health Insurance", [r"\bAditya\s+Birla\s+Health(?:\s+Insurance)?\b"]),
    ("ManipalCigna Health Insurance", [r"\bManipal\s*Cigna(?:\s+Health\s+Insurance)?\b"]),
    ("United India Insurance", [r"\bUnited\s+India\s+Insurance\b"]),
    ("National Insurance", [r"\bNational\s+Insurance\s+Company\b"]),
    ("Oriental Insurance", [r"\bOriental\s+Insurance\b"]),
    ("Acko General Insurance", [r"\bAcko(?:\s+General\s+Insurance)?\b"]),
    ("Go Digit General Insurance", [r"\b(?:Go\s+)?Digit(?:\s+General\s+Insurance)?\b"]),
    ("Kotak Mahindra General Insurance", [r"\bKotak\s+Mahindra\s+General\s+Insurance\b"]),
    ("Cholamandalam MS General Insurance", [r"\bCholamandalam\s+MS\b"]),
]

COMMON_EXCLUSIONS = [
    ("Cosmetic / Aesthetic Surgery", r"\b(cosmetic|aesthetic|plastic\s+surgery|beautification)\b"),
    ("Dental Treatment (Non-Accidental)", r"\b(dental\s+treatment|dental\s+care|orthodontic)\b"),
    ("Infertility / IVF / Assisted Reproduction", r"\b(infertility|ivf|assisted\s+reproduction|sterility)\b"),
    ("Self-Inflicted Injury / Suicide", r"\b(self[\-\s]+inflicted|suicide|intentional\s+self[\-\s]+injury)\b"),
    ("Substance / Alcohol Abuse", r"\b(alcohol(?:ism)?|intoxicant|substance\s+abuse|drug\s+abuse)\b"),
    ("War / Nuclear Perils", r"\b(war|invasion|nuclear|ionising\s+radiation)\b"),
    ("Obesity / Weight Control", r"\b(obesity|weight\s+control|bariatric)\b"),
    ("Experimental / Unproven Treatment", r"\b(experimental|unproven\s+treatment|investigational)\b"),
    ("Congenital External Anomalies", r"\b(congenital\s+external)\b"),
    ("Adventure / Hazardous Sports", r"\b(adventure\s+sports|hazardous\s+activities)\b"),
]


def _split_pages(raw_text: str) -> List[Tuple[int, str]]:
    """Split text by `--- Page N ---` markers if present."""
    parts = re.split(r"---\s*Page\s+(\d+)\s*---", raw_text)
    if len(parts) <= 1:
        return [(1, raw_text)]
    pages: List[Tuple[int, str]] = []
    for i in range(1, len(parts), 2):
        page_num = int(parts[i])
        body = parts[i + 1].strip() if i + 1 < len(parts) else ""
        if body:
            pages.append((page_num, body))
    return pages or [(1, raw_text)]


def _normalize_text(text: str) -> str:
    """Normalize horizontal whitespace while preserving line breaks."""
    text = unicodedata.normalize("NFKC", text).replace("â‚¹", "₹")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def _find_page_for_snippet(pages: List[Tuple[int, str]], snippet: str) -> int:
    s_norm = re.sub(r"\s+", " ", snippet).strip().lower()[:60]
    for pnum, ptext in pages:
        if s_norm and s_norm in re.sub(r"\s+", " ", ptext).lower():
            return pnum
    return 1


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


def _parse_amount_words(text: str) -> Optional[float]:
    small = dict(zip(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),
        range(20)))
    small.update(dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10))))
    scales = {"thousand": 1000, "lakh": 100000, "lakhs": 100000, "lac": 100000,
              "lacs": 100000, "crore": 10000000, "crores": 10000000}
    total = current = 0
    words = text.lower().replace("-", " ").split()
    if not words:
        return None
    for word in words:
        if word in ("and", "only"):
            continue
        if word in small:
            current += small[word]
        elif word == "hundred":
            current = (current or 1) * 100
        elif word in scales:
            total += (current or 1) * scales[word]
            current = 0
        else:
            return None
    return float(total + current)


def _identify_insurer(
    text: str, pages: List[Tuple[int, str]]
) -> Tuple[Optional[str], Dict[str, Any], Optional[str]]:
    """
    Identify insurer using header/label priority + frequency scoring.
    Never defaults to Star Health or any hardcoded insurer.
    """
    first_page = pages[0][1] if pages else text
    header_block = "\n".join(first_page.splitlines()[:12])

    # 1. Explicit label check (e.g., "Insurer: HDFC ERGO", "Issued by: ...")
    label_match = re.search(
        r"(?:Insurer(?:\s+Name)?|Insurance\s+Company|Issued\s+by|Underwritten\s+by)\s*[:\-]\s*([A-Za-z0-9 &.,\-]{3,70})",
        text,
        re.IGNORECASE,
    )

    scores: Dict[str, int] = {}
    evidence_map: Dict[str, str] = {}

    for canonical, pats in INSURER_PATTERNS:
        total_hits = 0
        header_hits = 0
        for pat in pats:
            total_hits += len(re.findall(pat, text, re.IGNORECASE))
            header_hits += len(re.findall(pat, header_block, re.IGNORECASE))
        if total_hits > 0:
            score = header_hits * 10 + total_hits
            if label_match and any(re.search(pat, label_match.group(1), re.IGNORECASE) for pat in pats):
                score += 25
            scores[canonical] = score
            evidence_map[canonical] = f"{total_hits} reference(s) (header hits: {header_hits})"

    if scores:
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        best_name, best_score = ranked[0]
        conflict_msg = None
        if len(ranked) > 1 and ranked[1][1] >= best_score * 0.8:
            conflict_msg = f"Multiple insurers referenced ({best_name} vs {ranked[1][0]}). Please verify."
        page_num = _find_page_for_snippet(pages, best_name.split()[0])
        return best_name, {
            "status": "conflict" if conflict_msg else "direct",
            "page": page_num,
            "evidence": evidence_map[best_name],
        }, conflict_msg

    # 2. Fallback to explicit label even if insurer is not in INSURER_PATTERNS
    if label_match:
        raw_ins = label_match.group(1).strip().splitlines()[0]
        raw_ins = re.split(r"\s{2,}|\|", raw_ins)[0].strip(" .,-")
        if len(raw_ins) >= 3:
            page_num = _find_page_for_snippet(pages, raw_ins)
            return raw_ins, {
                "status": "inferred",
                "page": page_num,
                "evidence": label_match.group(0).strip(),
            }, None

    return None, {"status": "unavailable", "page": None, "evidence": None}, None


def _extract_amounts_with_conflicts(
    text: str, pages: List[Tuple[int, str]], patterns: List[str]
) -> Tuple[Optional[float], Dict[str, Any], Optional[str]]:
    """Find all matching amounts; flag conflict if multiple distinct values exist."""
    found: List[Tuple[float, str]] = []
    for pat in patterns:
        for m in re.finditer(pat, text, re.IGNORECASE):
            num = m.group(1)
            unit = m.group(2) if m.lastindex and m.lastindex >= 2 else None
            parsed = _parse_indian_amount(num, unit)
            if parsed is not None and parsed > 0:
                found.append((parsed, m.group(0).strip()))

    if not found:
        return None, {"status": "unavailable", "page": None, "evidence": None}, None

    unique_vals = list(dict.fromkeys(v for v, _ in found))
    primary_val, primary_ev = found[0]
    page_num = _find_page_for_snippet(pages, primary_ev)

    if len(unique_vals) > 1:
        formatted = ", ".join(f"INR {v:,.0f}" for v in unique_vals[:3])
        return primary_val, {
            "status": "conflict",
            "page": page_num,
            "evidence": primary_ev,
        }, f"Multiple values found ({formatted}). Verify the applicable limit."

    return primary_val, {
        "status": "direct",
        "page": page_num,
        "evidence": primary_ev,
    }, None


def _extract_int(text: str, patterns: List[str], multiplier: int = 1) -> Tuple[Optional[int], Optional[str]]:
    for pat in patterns:
        match = re.search(pat, text, re.IGNORECASE)
        if match:
            try:
                val = int(float(match.group(1)))
                return val * multiplier, match.group(0).strip()
            except ValueError:
                continue
    return None, None


def extract_policy_fields(raw_text: str) -> Tuple[Dict[str, Any], List[str], Dict[str, str], Dict[str, Any], Dict[str, str]]:
    """
    Extract policy fields from text (from PDF or manual paste).
    Returns (extracted, unavailable_fields, confidence_notes, field_sources, conflicts).
    """
    text = _normalize_text(raw_text)
    pages = _split_pages(text)

    extracted: Dict[str, Any] = {}
    unavailable: List[str] = []
    notes: Dict[str, str] = {}
    sources: Dict[str, Any] = {}
    conflicts: Dict[str, str] = {}

    # 1. Policyholder Name
    holder_match = re.search(
        r"(?:Policyholder(?:\s+Name)?|Insured\s+Name|Proposer\s+Name|Name\s+of\s+(?:the\s+)?Insured)\s*[:\-]\s*([A-Za-z][A-Za-z .]{2,50})",
        text,
        re.IGNORECASE,
    )
    if holder_match:
        val = holder_match.group(1).strip().splitlines()[0]
        extracted["policyholder_name"] = val
        notes["policyholder_name"] = "Extracted directly from document."
        sources["policyholder_name"] = {
            "status": "direct",
            "page": _find_page_for_snippet(pages, holder_match.group(0)),
            "evidence": holder_match.group(0).strip(),
        }
    else:
        extracted["policyholder_name"] = None
        unavailable.append("policyholder_name")
        notes["policyholder_name"] = "Unavailable — enter manually if needed."
        sources["policyholder_name"] = {"status": "unavailable", "page": None, "evidence": None}

    # 2. Insurer Name (scored, never hardcoded)
    insurer, ins_src, ins_conflict = _identify_insurer(text, pages)
    extracted["insurer_name"] = insurer
    sources["insurer_name"] = ins_src
    if ins_conflict:
        conflicts["insurer_name"] = ins_conflict
    if insurer:
        notes["insurer_name"] = ins_conflict or f"Identified insurer ({ins_src.get('evidence')})."
    else:
        unavailable.append("insurer_name")
        notes["insurer_name"] = "Unavailable — please enter manually."

    # 3. Policy / Plan Name (never confuse with insurer name)
    pname_match = re.search(
        r"(?:Policy\s+Name|Plan\s+Name|Product\s+Name|Scheme\s+Name|Plan\s*/\s*Product)\s*[:\-]\s*([A-Za-z0-9 \-&()./]{3,80})",
        text,
        re.IGNORECASE,
    )
    policy_name = None
    if pname_match:
        candidate = pname_match.group(1).strip().splitlines()[0].strip(" .,-")
        if not insurer or candidate.lower() != insurer.lower():
            policy_name = candidate
            sources["policy_name"] = {
                "status": "direct",
                "page": _find_page_for_snippet(pages, pname_match.group(0)),
                "evidence": pname_match.group(0).strip(),
            }
            notes["policy_name"] = "Extracted from policy/plan label."

    if not policy_name:
        # Check first-page heading lines for common plan titles (not matching insurer name)
        first_lines = (pages[0][1] if pages else text).splitlines()[:8]
        for ln in first_lines:
            if re.search(r"\b(Optima|ReAssure|Health\s+Companion|Care\s+Supreme|Elevate|Aspire|Young\s+Star|Family\s+Health|Medi\s*Classic|Complete\s+Health|My:Health|Energy|Active\s+Assure)\b", ln, re.IGNORECASE):
                cleaned_ln = ln.strip(" :-")
                if not insurer or cleaned_ln.lower() != insurer.lower():
                    policy_name = cleaned_ln[:80]
                    sources["policy_name"] = {"status": "inferred", "page": 1, "evidence": cleaned_ln}
                    notes["policy_name"] = "Inferred from document heading."
                    break

    extracted["policy_name"] = policy_name
    if not policy_name:
        unavailable.append("policy_name")
        notes["policy_name"] = "Unavailable — please enter manually."
        sources["policy_name"] = {"status": "unavailable", "page": None, "evidence": None}

    # Plan Variant (optional extra metadata)
    variant_match = re.search(
        r"(?:Plan\s+Variant|Variant|Option)\s*[:\-]\s*([A-Za-z0-9 \-&]{2,40})",
        text,
        re.IGNORECASE,
    )
    extracted["plan_variant"] = variant_match.group(1).strip().splitlines()[0] if variant_match else None

    # 4. Policy Number
    pnum_match = re.search(
        r"(?:Policy\s+(?:No|Number)|Certificate\s+No)\s*[:\-.]?\s*([A-Z0-9/\-]{5,35})",
        text,
        re.IGNORECASE,
    )
    if pnum_match:
        extracted["policy_number"] = pnum_match.group(1).strip()
        notes["policy_number"] = "Extracted policy number."
        sources["policy_number"] = {
            "status": "direct",
            "page": _find_page_for_snippet(pages, pnum_match.group(0)),
            "evidence": pnum_match.group(0).strip(),
        }
    else:
        extracted["policy_number"] = None
        unavailable.append("policy_number")
        notes["policy_number"] = "Unavailable — policy number not found."
        sources["policy_number"] = {"status": "unavailable", "page": None, "evidence": None}

    # 5. Sum Insured
    sum_insured, si_src, si_conflict = _extract_amounts_with_conflicts(
        text,
        pages,
        [
            r"Sum\s+Insured\s*[:\-]?\s*(?:Rs\.?|INR|Rupees|₹)?\s*([\d,]+(?:\.\d+)?)\s*(Lakhs?|Lacs?|Crores?|Cr)?",
            r"(?:Base\s+)?Coverage\s+Amount\s*[:\-]?\s*(?:Rs\.?|INR|Rupees|₹)?\s*([\d,]+(?:\.\d+)?)\s*(Lakhs?|Lacs?|Crores?|Cr)?",
        ],
    )
    extracted["sum_insured"] = sum_insured
    sources["sum_insured"] = si_src
    if si_conflict:
        conflicts["sum_insured"] = si_conflict
    if sum_insured is not None:
        notes["sum_insured"] = si_conflict or "Extracted Sum Insured."
    else:
        unavailable.append("sum_insured")
        notes["sum_insured"] = "Unavailable — Enter Manually."

    # 6. Room Rent Limit (distinguish explicit 'At Actuals / No Cap' from unavailable)
    no_room_cap = re.search(
        r"Room\s+Rent[^.\n]{0,50}\b(at\s+actuals|no\s+cap(?:ping)?|no\s+sub[\-\s]?limit|unlimited)\b",
        text,
        re.IGNORECASE,
    )
    room_per_day, room_src, room_conflict = _extract_amounts_with_conflicts(
        text,
        pages,
        [
            r"Room\s+Rent(?:\s+Limit)?\s*[:\-]?\s*(?:Up\s+to\s*)?(?:Rs\.?|INR|Rupees|₹)\s*([\d,]+(?:\.\d+)?)\s*(?:per\s+day|/day)?",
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
        room_src = {
            "status": "inferred",
            "page": _find_page_for_snippet(pages, room_pct_match.group(0)),
            "evidence": room_pct_match.group(0).strip(),
        }

    extracted["room_rent_limit_per_day"] = room_per_day
    extracted["room_rent_limit_percent"] = room_pct
    if room_per_day is not None or room_pct is not None:
        sources["room_rent_limit_per_day"] = room_src
        if room_conflict:
            conflicts["room_rent_limit_per_day"] = room_conflict
        notes["room_rent_limit_per_day"] = room_conflict or "Extracted room rent limit."
    elif no_room_cap:
        sources["room_rent_limit_per_day"] = {
            "status": "direct",
            "page": _find_page_for_snippet(pages, no_room_cap.group(0)),
            "evidence": no_room_cap.group(0).strip(),
        }
        notes["room_rent_limit_per_day"] = "Policy states At Actuals / No Room Rent Cap (leave blank)."
    else:
        unavailable.append("room_rent_limit_per_day")
        sources["room_rent_limit_per_day"] = {"status": "unavailable", "page": None, "evidence": None}
        notes["room_rent_limit_per_day"] = "Unavailable — verify if capped or At Actuals."

    # 7. ICU Limit
    no_icu_cap = re.search(
        r"ICU(?:\s+Charges|\s+Limit)?[^.\n]{0,50}\b(at\s+actuals|no\s+cap(?:ping)?|unlimited)\b",
        text,
        re.IGNORECASE,
    )
    icu_per_day, icu_src, icu_conflict = _extract_amounts_with_conflicts(
        text,
        pages,
        [
            r"ICU(?:\s+Charges|\s+Limit)?\s*[:\-]?\s*(?:Up\s+to\s*)?(?:Rs\.?|INR|Rupees|₹)\s*([\d,]+(?:\.\d+)?)\s*(?:per\s+day|/day)?",
        ],
    )
    icu_pct_match = re.search(
        r"ICU(?:\s+Charges|\s+Limit)?\s*[:\-]?\s*(?:Up\s+to\s*)?(\d+(?:\.\d+)?)\s*%\s*of\s*Sum\s+Insured",
        text,
        re.IGNORECASE,
    )
    if icu_per_day is None and icu_pct_match and sum_insured is not None:
        icu_per_day = round((float(icu_pct_match.group(1)) / 100.0) * sum_insured, 2)
        icu_src = {
            "status": "inferred",
            "page": _find_page_for_snippet(pages, icu_pct_match.group(0)),
            "evidence": icu_pct_match.group(0).strip(),
        }

    extracted["icu_limit_per_day"] = icu_per_day
    if icu_per_day is not None:
        sources["icu_limit_per_day"] = icu_src
        if icu_conflict:
            conflicts["icu_limit_per_day"] = icu_conflict
        notes["icu_limit_per_day"] = icu_conflict or "Extracted ICU daily limit."
    elif no_icu_cap:
        sources["icu_limit_per_day"] = {
            "status": "direct",
            "page": _find_page_for_snippet(pages, no_icu_cap.group(0)),
            "evidence": no_icu_cap.group(0).strip(),
        }
        notes["icu_limit_per_day"] = "Policy states ICU covered At Actuals / No Cap (leave blank)."
    else:
        unavailable.append("icu_limit_per_day")
        sources["icu_limit_per_day"] = {"status": "unavailable", "page": None, "evidence": None}
        notes["icu_limit_per_day"] = "Unavailable — enter manually if capped."

    # 8. Initial Waiting Period (strictly days)
    waiting_days, wait_ev = _extract_int(
        text,
        [
            r"(?:Initial\s+)?Waiting\s+Period\s*[:\-]?\s*(\d+)\s*days?\b",
            r"\b(\d+)\s*days?\s+(?:initial\s+)?waiting\s+period\b",
        ],
    )
    extracted["waiting_period_days"] = waiting_days
    if waiting_days is not None:
        notes["waiting_period_days"] = "Extracted initial waiting period (days)."
        sources["waiting_period_days"] = {
            "status": "direct",
            "page": _find_page_for_snippet(pages, wait_ev or ""),
            "evidence": wait_ev,
        }
    else:
        unavailable.append("waiting_period_days")
        notes["waiting_period_days"] = "Unavailable — Enter Manually."
        sources["waiting_period_days"] = {"status": "unavailable", "page": None, "evidence": None}

    # 9. Pre-Existing Disease (PED) Waiting Period (strictly months, converting years -> months)
    ped_months, ped_ev = _extract_int(
        text,
        [
            r"(?:Pre[\-\s]+Existing\s+Disease|PED)\s+(?:Waiting\s+Period)?\s*[:\-]?\s*(\d+)\s*months?\b",
            r"(?:Pre[\-\s]+Existing\s+Disease|PED)[^.\n]{0,45}\b(\d+)\s*months?\b",
        ],
    )
    if ped_months is None:
        ped_months, ped_ev = _extract_int(
            text,
            [
                r"(?:Pre[\-\s]+Existing\s+Disease|PED)\s+(?:Waiting\s+Period)?\s*[:\-]?\s*(\d+)\s*years?\b",
                r"(?:Pre[\-\s]+Existing\s+Disease|PED)[^.\n]{0,45}\b(\d+)\s*years?\b",
            ],
            multiplier=12,
        )
    extracted["ped_waiting_period_months"] = ped_months
    if ped_months is not None:
        notes["ped_waiting_period_months"] = "Extracted PED waiting period (months)."
        sources["ped_waiting_period_months"] = {
            "status": "direct",
            "page": _find_page_for_snippet(pages, ped_ev or ""),
            "evidence": ped_ev,
        }
    else:
        unavailable.append("ped_waiting_period_months")
        notes["ped_waiting_period_months"] = "Unavailable — Enter Manually."
        sources["ped_waiting_period_months"] = {"status": "unavailable", "page": None, "evidence": None}

    # 10. Co-payment % (must have % sign so INR is never confused with %)
    copay_match = re.search(
        r"(?:Co[\-\s]?payment|Co[\-\s]?pay)\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*%",
        text,
        re.IGNORECASE,
    )
    if copay_match:
        extracted["co_payment_percent"] = float(copay_match.group(1))
        notes["co_payment_percent"] = "Extracted co-payment percentage."
        sources["co_payment_percent"] = {
            "status": "direct",
            "page": _find_page_for_snippet(pages, copay_match.group(0)),
            "evidence": copay_match.group(0).strip(),
        }
    elif re.search(r"(?:no|nil|zero)\s+co[\-\s]?payment", text, re.IGNORECASE):
        extracted["co_payment_percent"] = 0.0
        notes["co_payment_percent"] = "Policy specifies Zero / Nil co-payment."
        sources["co_payment_percent"] = {"status": "direct", "page": 1, "evidence": "Nil co-payment"}
    else:
        extracted["co_payment_percent"] = None
        unavailable.append("co_payment_percent")
        notes["co_payment_percent"] = "Unavailable — Enter Manually (0 if none)."
        sources["co_payment_percent"] = {"status": "unavailable", "page": None, "evidence": None}

    # 11. Deductible (must be currency, not %)
    deductible, ded_src, ded_conflict = _extract_amounts_with_conflicts(
        text,
        pages,
        [
            r"Deductible\s*[:\-]?\s*(?:Rs\.?|INR|Rupees|₹)\s*([\d,]+(?:\.\d+)?)\s*(Lakhs?|Lacs?)?",
        ],
    )
    extracted["deductible_amount"] = deductible
    sources["deductible_amount"] = ded_src
    if ded_conflict:
        conflicts["deductible_amount"] = ded_conflict
    if deductible is not None:
        notes["deductible_amount"] = ded_conflict or "Extracted policy deductible."
    elif re.search(r"(?:no|nil|zero)\s+deductible", text, re.IGNORECASE):
        extracted["deductible_amount"] = 0.0
        notes["deductible_amount"] = "Policy specifies Zero / Nil deductible."
        sources["deductible_amount"] = {"status": "direct", "page": 1, "evidence": "Nil deductible"}
    else:
        unavailable.append("deductible_amount")
        notes["deductible_amount"] = "Unavailable — Enter Manually (0 if none)."

    # 12. Pre & Post Hospitalization Days
    pre_days, pre_ev = _extract_int(text, [r"Pre[\-\s]+hospitali[sz]ation\s*[:\-]?\s*(\d+)\s*days?\b"])
    post_days, post_ev = _extract_int(text, [r"Post[\-\s]+hospitali[sz]ation\s*[:\-]?\s*(\d+)\s*days?\b"])
    extracted["pre_hospitalization_days"] = pre_days
    extracted["post_hospitalization_days"] = post_days
    if pre_days is None:
        unavailable.append("pre_hospitalization_days")
        notes["pre_hospitalization_days"] = "Unavailable — Enter Manually."
    else:
        sources["pre_hospitalization_days"] = {
            "status": "direct",
            "page": _find_page_for_snippet(pages, pre_ev or ""),
            "evidence": pre_ev,
        }
    if post_days is None:
        unavailable.append("post_hospitalization_days")
        notes["post_hospitalization_days"] = "Unavailable — Enter Manually."
    else:
        sources["post_hospitalization_days"] = {
            "status": "direct",
            "page": _find_page_for_snippet(pages, post_ev or ""),
            "evidence": post_ev,
        }

    # 13. Exclusions
    found_exclusions = [label for label, pat in COMMON_EXCLUSIONS if re.search(pat, text, re.IGNORECASE)]
    extracted["exclusions"] = found_exclusions
    notes["exclusions"] = (
        f"Detected {len(found_exclusions)} exclusion clause(s) from document."
        if found_exclusions
        else "No standard exclusion keywords matched; review policy exclusions manually."
    )

    # 14. Sub-limits
    sub_limits: Dict[str, float] = {}
    sub_patterns = [
        ("Cataract", r"Cataract[^.\n]{0,50}(?:Rs\.?|INR|Rupees|₹)\s*([\d,]+(?:\.\d+)?)\s*(Lakhs?|Lacs?)?"),
        ("Maternity", r"Maternity[^.\n]{0,50}(?:Rs\.?|INR|Rupees|₹)\s*([\d,]+(?:\.\d+)?)\s*(Lakhs?|Lacs?)?"),
        ("Knee Replacement", r"Knee\s+Replacement[^.\n]{0,50}(?:Rs\.?|INR|Rupees|₹)\s*([\d,]+(?:\.\d+)?)\s*(Lakhs?|Lacs?)?"),
        ("Hernia", r"Hernia[^.\n]{0,50}(?:Rs\.?|INR|Rupees|₹)\s*([\d,]+(?:\.\d+)?)\s*(Lakhs?|Lacs?)?"),
    ]
    for label, pat in sub_patterns:
        val, _, _ = _extract_amounts_with_conflicts(text, pages, [pat])
        if val is not None:
            sub_limits[label] = val
    extracted["sub_limits"] = sub_limits
    if sub_limits:
        evidence = [(page, line) for page, body in pages for line in body.splitlines()
                    if any(name.lower() in line.lower() for name in sub_limits)]
        sources["sub_limits"] = {
            "status": "requires_verification", "page": evidence[0][0] if evidence else None,
            "evidence": [line for _, line in evidence[:10]],
        }

    for field, label in (("sum_insured", r"Sum\s+Insured"), ("deductible_amount", "Deductible"),
                         ("room_rent_limit_per_day", r"Room\s+Rent(?:\s+Limit)?"),
                         ("icu_limit_per_day", r"ICU(?:\s+Limit)?")):
        if extracted.get(field) is not None:
            continue
        match = re.search(r"(?im)\b" + label + r"\s*[:\-]?\s*Rupees\s+([a-z][a-z -]+)\s*$", text)
        amount = _parse_amount_words(match.group(1)) if match else None
        if amount is not None:
            extracted[field] = amount
            sources[field] = {"status": "direct", "page": _find_page_for_snippet(pages, match.group()),
                              "evidence": match.group().strip()}
            if field in unavailable:
                unavailable.remove(field)
            notes[field] = "Extracted from written currency amount."

    # Resolve units before interpreting a numeric room limit as currency.
    pct = re.search(
        r"Room\s+Rent(?:\s+Limit)?\s*[:\-]?\s*(?:Up\s+to\s*)?"
        r"(?:(?:Rs\.?|INR|Rupees|₹|Rupees)\s*)?(\d+(?:\.\d+)?)\s*%\s*of\s*(?:Sum\s+Insured|SI)",
        text, re.I,
    )
    if pct:
        extracted["room_rent_limit_percent"] = float(pct.group(1))
        extracted["room_rent_limit_per_day"] = None
        sources["room_rent_limit_per_day"] = {
            "status": "direct", "page": _find_page_for_snippet(pages, pct.group()), "evidence": pct.group()
        }
        conflicts.pop("room_rent_limit_per_day", None)

    # Initial and PED periods have different meanings. Only accept explicit initial labels.
    initial, initial_ev = _extract_int(text, [
        r"\bInitial\s+Waiting\s+Period\s*[:\-]?\s*(\d+)\s*days?\b",
        r"\bInitial\s+Waiting\s+Period\s+of\s+(\d+)\s*days?\b",
        r"\bInitial\s+waiting\s+(?:period\s+)?of\s+(\d+)\s*days?\b",
    ])
    extracted["waiting_period_days"] = initial
    if initial is None:
        if "waiting_period_days" not in unavailable:
            unavailable.append("waiting_period_days")
        sources["waiting_period_days"] = {"status": "unavailable", "page": None, "evidence": None}
    else:
        if "waiting_period_days" in unavailable:
            unavailable.remove("waiting_period_days")
        sources["waiting_period_days"] = {"status": "direct", "page": _find_page_for_snippet(pages, initial_ev), "evidence": initial_ev}

    # Match exclusion terms only inside explicitly exclusion-labelled clauses.
    exclusion_lines = [line for line in text.splitlines()
                       if re.search(r"\b(?:excluded|exclusions?|not\s+covered)\b", line, re.I)
                       and not re.search(r"\b(?:not\s+excluded|no\s+exclusions?|is\s+covered|are\s+covered)\b", line, re.I)]
    extracted["exclusions"] = [label for label, pat in COMMON_EXCLUSIONS
                               if any(re.search(pat, line, re.I) for line in exclusion_lines)]
    sources["exclusions"] = {"status": "requires_verification", "evidence": exclusion_lines[:10], "page": None}
    clauses = []
    for page, body in pages:
        for line in body.splitlines():
            if re.search(r"\b(waiting\s+period|claim\s+documents?|documentation|exclusions?|sub[\s-]?limits?)\b", line, re.I):
                clauses.append({"text": line[:500], "page": page, "status": "requires_verification"})
    extracted["conditions"] = clauses[:100]
    disease_waits = {}
    for m in re.finditer(
        r"(?im)^\s*([A-Za-z][A-Za-z /-]{2,50}?)\s+(?:specific\s+)?waiting\s+period"
        r"\s*[:\-]?\s*(\d+)\s*(months?|years?)\b", text
    ):
        name = m.group(1).strip()
        if not re.search(r"initial|pre[ -]?existing|\bPED\b", name, re.I):
            disease_waits[name] = int(m.group(2)) * (12 if m.group(3).lower().startswith("year") else 1)
    extracted["disease_waiting_periods"] = disease_waits
    if disease_waits:
        sources["disease_waiting_periods"] = {
            "status": "requires_verification",
            "evidence": [line for _, body in pages for line in body.splitlines()
                         if any(name.lower() in line.lower() for name in disease_waits)][:10],
        }

    # General labelled treatment caps, retaining evidence for review.
    for m in re.finditer(
        r"(?im)^\s*(?:Sub[\s-]?limit[s]?\s*[:\-]?\s*)?"
        r"([A-Za-z][A-Za-z /-]{2,60}?)\s+(?:up\s+to|maximum|capped\s+at)\s*"
        r"(?:Rs\.?|INR|Rupees|₹|Rupees)\s*([\d,]+(?:\.\d+)?)\s*(Lakhs?|Lacs?|Crores?|Cr)?\b",
        text,
    ):
        amount = _parse_indian_amount(m.group(2), m.group(3))
        if amount is not None:
            extracted["sub_limits"].setdefault(m.group(1).strip(), amount)
    if extracted["sub_limits"] and "sub_limits" not in sources:
        sources["sub_limits"] = {"status": "requires_verification", "evidence": "Labelled treatment cap"}
    return extracted, unavailable, notes, sources, conflicts
