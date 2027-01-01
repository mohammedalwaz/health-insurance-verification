"""Rule-based policy verification engine (kept separate from calculation logic)."""

from typing import Any, Dict, List, Optional, Tuple
import re
from .models import ExpenseInput, PolicyCreate, RuleCheckResult


def apply_global_rules_to_policy(
    policy: PolicyCreate, global_rules: List[Dict[str, Any]]
) -> Tuple[PolicyCreate, List[str]]:
    """
    Merge active admin-managed global baseline rules with policy-specific conditions.
    Policy-specific values extracted from uploaded PDFs take precedence when explicitly set,
    while global rules supply baselines/floors and are clearly noted.
    """
    if not global_rules:
        return policy, []

    updated = policy.model_copy(deep=True)
    notes: List[str] = []

    for r in global_rules:
        if not r.get("is_active", True):
            continue
        code = r.get("rule_code", "")
        val = r.get("threshold_value")
        params = r.get("rule_params") or {}

        if code == "GLOBAL_ROOM_RENT" and val is not None:
            if updated.room_rent_limit_per_day is None and updated.room_rent_limit_percent is None:
                updated.room_rent_limit_per_day = float(val)
                notes.append(f"Applied Admin Global Rule: Room Rent Cap INR {float(val):,.0f}/day.")

        elif code == "GLOBAL_ICU_LIMIT" and val is not None:
            if updated.icu_limit_per_day is None:
                updated.icu_limit_per_day = float(val)
                notes.append(f"Applied Admin Global Rule: ICU Limit INR {float(val):,.0f}/day.")

        elif code == "GLOBAL_INITIAL_WAIT" and val is not None:
            if updated.waiting_period_days is None or updated.waiting_period_days < int(float(val)):
                updated.waiting_period_days = int(float(val))
                notes.append(f"Applied Admin Global Rule: Initial Waiting Period {int(float(val))} days.")

        elif code == "GLOBAL_PED_WAIT" and val is not None:
            if updated.ped_waiting_period_months is None or updated.ped_waiting_period_months < int(float(val)):
                updated.ped_waiting_period_months = int(float(val))
                notes.append(f"Applied Admin Global Rule: PED Waiting Period {int(float(val))} months.")

        elif code == "GLOBAL_CO_PAYMENT" and val is not None:
            if updated.co_payment_percent is None or updated.co_payment_percent < float(val):
                updated.co_payment_percent = float(val)
                notes.append(f"Applied Admin Global Rule: Co-payment floor {float(val)}%.")

        elif code == "GLOBAL_DEDUCTIBLE" and val is not None:
            if updated.deductible_amount is None or updated.deductible_amount < float(val):
                updated.deductible_amount = float(val)
                notes.append(f"Applied Admin Global Rule: Deductible floor INR {float(val):,.0f}.")

        elif code == "GLOBAL_SUB_LIMITS" and isinstance(params, dict):
            for k, v in params.items():
                if k not in updated.sub_limits:
                    updated.sub_limits[k] = float(v)
                    notes.append(f"Applied Admin Global Sub-limit: {k} = INR {float(v):,.0f}.")

        elif code == "GLOBAL_EXCLUSIONS" and isinstance(params, dict):
            for item in params.get("items", []):
                if item not in updated.exclusions:
                    updated.exclusions.append(item)
                    notes.append(f"Applied Admin Global Exclusion: {item}.")

    for field in ("room_rent_limit_per_day", "icu_limit_per_day", "waiting_period_days",
                  "ped_waiting_period_months", "co_payment_percent", "deductible_amount",
                  "sub_limits", "exclusions"):
        if getattr(updated, field) != getattr(policy, field):
            updated.field_sources[field] = {
                "status": "Average Estimated", "evidence": "Explicitly requested illustrative baseline"
            }
    return updated, notes


def resolve_effective_room_limit(policy: PolicyCreate) -> Optional[float]:
    """Return effective daily room rent limit in INR, if configured."""
    if policy.room_rent_limit_per_day is not None:
        return policy.room_rent_limit_per_day
    if policy.room_rent_limit_percent is not None and policy.sum_insured > 0:
        return round((policy.room_rent_limit_percent / 100.0) * policy.sum_insured, 2)
    return None


def matching_disease_wait(policy, treatment_name):
    for name, months in policy.disease_waiting_periods.items():
        if name.strip().lower() == treatment_name.strip().lower():
            return name, months
    return None


def find_matching_exclusion(policy: PolicyCreate, treatment_name: str) -> Optional[str]:
    """Check if the treatment name matches any policy exclusion."""
    t_lower = treatment_name.lower()
    generic = {"surgery", "treatment", "procedure", "non-accidental", "and", "the"}
    for excl in policy.exclusions:
        keywords = [w.lower() for w in excl.replace("/", " ").split()
                    if len(w) > 3 and w.lower() not in generic]
        if any(re.search(r"\b" + re.escape(kw) + r"\b", t_lower) for kw in keywords):
            return excl
    return None


def find_matching_sub_limit(policy: PolicyCreate, treatment_name: str) -> Optional[tuple[str, float]]:
    """Check if the treatment falls under any policy sub-limit."""
    t_lower = treatment_name.lower()
    for key, limit in policy.sub_limits.items():
        k_lower = key.lower()
        words = re.findall(r"\w+", k_lower)
        if words and all(re.search(r"\b" + re.escape(word) + r"\b", t_lower) for word in words):
            return key, float(limit)
    return None


def verify_policy_rules(
    policy: PolicyCreate,
    expenses: ExpenseInput,
    global_rule_notes: Optional[List[str]] = None,
) -> List[RuleCheckResult]:
    """Evaluate all policy rules against hospitalization expenses and return clear reasons."""
    results: List[RuleCheckResult] = []

    if global_rule_notes:
        results.append(
            RuleCheckResult(
                rule_code="ADMIN_GLOBAL_RULES_SYNC",
                rule_name="Admin Baseline Rules Applied",
                category="coverage",
                status="WARNING",
                reason=" | ".join(global_rule_notes),
            )
        )

    # 1. Exclusion check
    matched_excl = find_matching_exclusion(policy, expenses.treatment_name)
    if matched_excl:
        results.append(
            RuleCheckResult(
                rule_code="EXCLUSION_CHECK",
                rule_name="Policy Exclusion Check",
                category="exclusion",
                status="FAIL",
                deduction_amount=0.0,
                reason=f"Treatment '{expenses.treatment_name}' matches policy exclusion: '{matched_excl}'.",
            )
        )
    else:
        results.append(
            RuleCheckResult(
                rule_code="EXCLUSION_CHECK",
                rule_name="Policy Exclusion Check",
                category="exclusion",
                status="PASS",
                reason=f"'{expenses.treatment_name}' is not listed under policy exclusions.",
            )
        )

    # 2. Initial waiting period
    if expenses.policy_tenure_days < policy.waiting_period_days:
        results.append(
            RuleCheckResult(
                rule_code="INITIAL_WAITING_PERIOD",
                rule_name="Initial Waiting Period",
                category="waiting_period",
                status="FAIL",
                reason=(
                    f"Policy tenure ({expenses.policy_tenure_days} days) is less than the "
                    f"initial waiting period ({policy.waiting_period_days} days)."
                ),
            )
        )
    else:
        results.append(
            RuleCheckResult(
                rule_code="INITIAL_WAITING_PERIOD",
                rule_name="Initial Waiting Period",
                category="waiting_period",
                status="PASS",
                reason=(
                    f"Policy tenure ({expenses.policy_tenure_days} days) satisfies the "
                    f"{policy.waiting_period_days}-day initial waiting period."
                ),
            )
        )

    # 3. Pre-existing disease (PED) waiting period
    ped_days_required = (policy.ped_waiting_period_months or 0) * 30
    if expenses.is_pre_existing_condition:
        if expenses.policy_tenure_days < ped_days_required:
            results.append(
                RuleCheckResult(
                    rule_code="PED_WAITING_PERIOD",
                    rule_name="Pre-Existing Disease (PED) Waiting Period",
                    category="waiting_period",
                    status="FAIL",
                    reason=(
                        f"Claim is marked as Pre-Existing Disease; tenure ({expenses.policy_tenure_days} days) "
                        f"is below the {policy.ped_waiting_period_months}-month ({ped_days_required} days) PED waiting period."
                    ),
                )
            )
        else:
            results.append(
                RuleCheckResult(
                    rule_code="PED_WAITING_PERIOD",
                    rule_name="Pre-Existing Disease (PED) Waiting Period",
                    category="waiting_period",
                    status="PASS",
                    reason=f"PED waiting period of {policy.ped_waiting_period_months} months is satisfied.",
                )
            )
    else:
        results.append(
            RuleCheckResult(
                rule_code="PED_WAITING_PERIOD",
                rule_name="Pre-Existing Disease (PED) Waiting Period",
                category="waiting_period",
                status="NOT_APPLICABLE",
                reason="Hospitalization is not marked as a pre-existing condition.",
            )
        )

    # 4. Room rent limit check
    room_limit = resolve_effective_room_limit(policy)
    normal_days = max(0, expenses.hospitalization_days - expenses.icu_days)
    if room_limit is not None and expenses.room_charges > 0:
        allowed_room = round(room_limit * normal_days, 2)
        if expenses.room_charges > allowed_room:
            excess = round(expenses.room_charges - allowed_room, 2)
            results.append(
                RuleCheckResult(
                    rule_code="ROOM_RENT_LIMIT",
                    rule_name="Room Rent Limit",
                    category="room_rent",
                    status="FAIL",
                    deduction_amount=excess,
                    reason=(
                        f"Room charges (INR {expenses.room_charges:,.2f}) exceed allowed limit of "
                        f"INR {room_limit:,.2f}/day x {normal_days} day(s) = INR {allowed_room:,.2f}. "
                        f"Excess INR {excess:,.2f} deducted."
                    ),
                )
            )
        else:
            results.append(
                RuleCheckResult(
                    rule_code="ROOM_RENT_LIMIT",
                    rule_name="Room Rent Limit",
                    category="room_rent",
                    status="PASS",
                    reason=(
                        f"Room charges (INR {expenses.room_charges:,.2f}) are within the "
                        f"INR {allowed_room:,.2f} limit."
                    ),
                )
            )
    else:
        results.append(
            RuleCheckResult(
                rule_code="ROOM_RENT_LIMIT",
                rule_name="Room Rent Limit",
                category="room_rent",
                status="NOT_APPLICABLE",
                reason="No room rent cap specified or room charges are zero.",
            )
        )

    # 5. ICU limit check
    if policy.icu_limit_per_day is not None and expenses.icu_charges > 0:
        icu_days = max(1, expenses.icu_days)
        allowed_icu = round(policy.icu_limit_per_day * icu_days, 2)
        if expenses.icu_charges > allowed_icu:
            excess_icu = round(expenses.icu_charges - allowed_icu, 2)
            results.append(
                RuleCheckResult(
                    rule_code="ICU_LIMIT",
                    rule_name="ICU Daily Limit",
                    category="icu_limit",
                    status="FAIL",
                    deduction_amount=excess_icu,
                    reason=(
                        f"ICU charges (INR {expenses.icu_charges:,.2f}) exceed allowed limit of "
                        f"INR {policy.icu_limit_per_day:,.2f}/day x {icu_days} day(s) = INR {allowed_icu:,.2f}. "
                        f"Excess INR {excess_icu:,.2f} deducted."
                    ),
                )
            )
        else:
            results.append(
                RuleCheckResult(
                    rule_code="ICU_LIMIT",
                    rule_name="ICU Daily Limit",
                    category="icu_limit",
                    status="PASS",
                    reason=f"ICU charges (INR {expenses.icu_charges:,.2f}) are within the INR {allowed_icu:,.2f} limit.",
                )
            )
    else:
        results.append(
            RuleCheckResult(
                rule_code="ICU_LIMIT",
                rule_name="ICU Daily Limit",
                category="icu_limit",
                status="NOT_APPLICABLE",
                reason="No ICU cap specified or ICU charges are zero.",
            )
        )

    # 6. Sub-limit check
    matched_sub = find_matching_sub_limit(policy, expenses.treatment_name)
    if matched_sub:
        sub_name, sub_cap = matched_sub
        results.append(
            RuleCheckResult(
                rule_code="SUB_LIMIT_CHECK",
                rule_name=f"Sub-limit ({sub_name})",
                category="sub_limit",
                status="WARNING",
                reason=f"Treatment is subject to a policy sub-limit cap of INR {sub_cap:,.2f}.",
            )
        )
    else:
        results.append(
            RuleCheckResult(
                rule_code="SUB_LIMIT_CHECK",
                rule_name="Treatment Sub-limit Check",
                category="sub_limit",
                status="PASS",
                reason="No specific disease/procedure sub-limit applies.",
            )
        )

    # 7. Deductible check
    if policy.deductible_amount > 0:
        results.append(
            RuleCheckResult(
                rule_code="DEDUCTIBLE_CHECK",
                rule_name="Policy Deductible",
                category="deductible",
                status="WARNING",
                deduction_amount=policy.deductible_amount,
                reason=f"A fixed deductible of INR {policy.deductible_amount:,.2f} applies before insurer payout.",
            )
        )
    else:
        results.append(
            RuleCheckResult(
                rule_code="DEDUCTIBLE_CHECK",
                rule_name="Policy Deductible",
                category="deductible",
                status="PASS",
                reason="Zero deductible policy.",
            )
        )

    # 8. Co-payment check
    if policy.co_payment_percent > 0:
        results.append(
            RuleCheckResult(
                rule_code="CO_PAYMENT_CHECK",
                rule_name="Co-payment Clause",
                category="co_payment",
                status="WARNING",
                reason=f"A {policy.co_payment_percent}% co-payment applies on the admissible claim amount.",
            )
        )
    else:
        results.append(
            RuleCheckResult(
                rule_code="CO_PAYMENT_CHECK",
                rule_name="Co-payment Clause",
                category="co_payment",
                status="PASS",
                reason="0% co-payment; no percentage co-pay deduction.",
            )
        )

    disease_wait = matching_disease_wait(policy, expenses.treatment_name)
    if disease_wait:
        name, months = disease_wait
        satisfied = expenses.policy_tenure_days >= months * 30
        results.append(RuleCheckResult(
            rule_code="DISEASE_WAITING_PERIOD", rule_name=f"{name} waiting period",
            category="waiting_period", status="PASS" if satisfied else "FAIL",
            reason=f"Recorded waiting period is {months} months; tenure is {expenses.policy_tenure_days} days.",
        ))
    return results
