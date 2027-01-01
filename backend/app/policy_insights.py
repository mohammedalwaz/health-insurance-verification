"""Policy-supported review points with explicit provenance."""


def policy_risk_points(policy):
    sources = policy.field_sources
    points = []

    def add(field, title, category, explanation, impact, avoid, action, severity):
        source = sources.get(field, {})
        points.append({
            "title": title, "category": category, "explanation": explanation,
            "why_it_matters": impact, "what_to_avoid": avoid, "recommended_action": action,
            "severity": severity, "source_status": source.get("status", "Requires Verification"),
            "page": source.get("page"), "source_clause": source.get("evidence"),
        })

    if policy.waiting_period_days:
        add("waiting_period_days", "Initial waiting period", "waiting_period",
            f"Recorded initial period is {policy.waiting_period_days} days.",
            "Admissions during an applicable waiting period may be excluded.",
            "Assuming immediate coverage", "Confirm exceptions and the policy start date.", "High")
    if policy.room_rent_limit_per_day is not None or policy.room_rent_limit_percent is not None:
        add("room_rent_limit_per_day", "Room rent limit", "room_rent",
            "A room rent limit is recorded.", "Excess room charges may increase out-of-pocket costs.",
            "Choosing a room without checking the limit", "Confirm the applicable daily cap with the insurer.", "Medium")
    if policy.icu_limit_per_day is not None:
        add("icu_limit_per_day", "ICU limit", "icu_limit", "An ICU limit is recorded.",
            "ICU charges above the limit may be patient-paid.", "Assuming unlimited ICU cover",
            "Check ICU tariffs and policy terms.", "Medium")
    if policy.co_payment_percent:
        add("co_payment_percent", "Co-payment", "co_payment",
            f"Recorded co-payment is {policy.co_payment_percent}%.",
            "A share of admissible costs may remain payable.", "Budgeting for full reimbursement",
            "Confirm the co-payment basis.", "Medium")
    if policy.deductible_amount:
        add("deductible_amount", "Deductible", "deductible",
            f"Recorded deductible is INR {policy.deductible_amount:,.2f}.",
            "The deductible reduces the estimated payout.", "Ignoring the deductible in budgeting",
            "Confirm how the deductible applies.", "Medium")
    if policy.exclusions:
        add("exclusions", "Recorded exclusions", "exclusion", ", ".join(policy.exclusions),
            "Applicable exclusions can affect coverage.", "Assuming all treatments are covered",
            "Review the exact exclusion clauses.", "High")
    if policy.sub_limits:
        add("sub_limits", "Treatment sublimits", "sub_limit", "Treatment-specific caps are recorded.",
            "A treatment cap may reduce reimbursement.", "Ignoring procedure-specific caps",
            "Confirm the applicable treatment and cap.", "Medium")
    for name, months in policy.disease_waiting_periods.items():
        add("disease_waiting_periods", f"{name} waiting period", "waiting_period",
            f"A {months}-month period is recorded for {name}.",
            "An admission during the applicable period may be excluded.",
            "Assuming immediate cover for this condition", "Confirm the clause and exceptions.", "High")
    for clause in policy.conditions:
        if "document" in str(clause.get("text", "")).lower():
            add("conditions", "Claim documentation to review", "documentation",
                str(clause.get("text", "")), "Missing documentation may delay assessment.",
                "Submitting without reviewing requirements", "Confirm the required documents with the insurer.",
                "Low")
            points[-1]["page"] = clause.get("page")
            points[-1]["source_clause"] = clause.get("text")
            break
    priority = {"High": 0, "Medium": 1, "Low": 2}
    return sorted(points, key=lambda point: priority.get(point["severity"], 3))[:4]
