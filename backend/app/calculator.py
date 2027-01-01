"""
Transparent step-by-step insurance calculation engine.

Documented Rule Application Order (no double-counting):
1. Gross Total Expense summation.
2. Exclusions & Waiting Period eligibility gate (if triggered, 100% non-eligible).
3. Room Rent daily cap deduction.
4. ICU daily cap deduction.
5. Disease/Treatment Sub-limit cap (applied to remaining amount after Room/ICU caps).
6. Policy Deductible subtraction (applied to eligible amount).
7. Co-payment percentage deduction (applied to post-deductible admissible amount).
8. Sum Insured ceiling cap (any excess above Sum Insured is patient responsibility).
"""

from typing import List
from decimal import Decimal, ROUND_HALF_UP
from .models import CalculationBreakdown, CalculationStep, ExpenseInput, PolicyCreate
from .rule_engine import (
    matching_disease_wait,
    find_matching_exclusion,
    find_matching_sub_limit,
    resolve_effective_room_limit,
)


def money_round(value, places=2):
    return float(Decimal(str(value)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def annotate_steps(steps, policy):
    fields = {
        2: ("waiting_period_days", "ped_waiting_period_months", "exclusions", "disease_waiting_periods"),
        3: ("room_rent_limit_per_day",), 4: ("icu_limit_per_day",),
        5: ("sub_limits",), 6: ("deductible_amount",), 7: ("co_payment_percent",),
        8: ("sum_insured",),
    }
    for step in steps:
        statuses = {policy.field_sources.get(field, {}).get("status")
                    for field in fields.get(step.step_number, ())}
        statuses.discard(None)
        if statuses:
            step.source_status = ", ".join(sorted(statuses))
        elif step.step_number in fields:
            step.source_status = "Requires Verification"


def calculate_insurance_claim(policy: PolicyCreate, expenses: ExpenseInput) -> CalculationBreakdown:
    """Compute transparent claim breakdown with exact reconciliation."""
    policy.require_calculable(expenses)
    amounts = [expenses.room_charges, expenses.icu_charges, expenses.surgery_charges,
               expenses.medicines, expenses.tests, expenses.doctor_fees, expenses.nursing_charges,
               expenses.other_expenses, *expenses.additional_expenses.values()]
    total_expense = money_round(sum(Decimal(str(value)) for value in amounts))

    steps: List[CalculationStep] = []
    running = total_expense

    steps.append(
        CalculationStep(
            step_number=1,
            title="Total Hospitalization Expense",
            description="Sum of room, ICU, surgery, medicines, diagnostic tests, doctor fees, nursing, and other charges.",
            amount_before=total_expense,
            deduction=0.0,
            amount_after=running,
        )
    )

    # Gate 2: Exclusions & Waiting Periods
    matched_excl = find_matching_exclusion(policy, expenses.treatment_name)
    initial_wait_fail = expenses.policy_tenure_days < policy.waiting_period_days
    ped_wait_fail = (
        expenses.is_pre_existing_condition
        and expenses.policy_tenure_days < (policy.ped_waiting_period_months * 30)
    )
    disease_wait = matching_disease_wait(policy, expenses.treatment_name)
    disease_wait_fail = bool(disease_wait and expenses.policy_tenure_days < disease_wait[1] * 30)

    if matched_excl or initial_wait_fail or ped_wait_fail or disease_wait_fail:
        reasons = []
        if matched_excl:
            reasons.append(f"Excluded treatment ({matched_excl})")
        if initial_wait_fail:
            reasons.append(f"Initial waiting period ({policy.waiting_period_days} days) not met")
        if ped_wait_fail:
            reasons.append(f"PED waiting period ({policy.ped_waiting_period_months} months) not met")
        if disease_wait_fail:
            reasons.append(f"{disease_wait[0]} waiting period ({disease_wait[1]} months) not met")

        exclusion_deduction = total_expense
        steps.append(
            CalculationStep(
                step_number=2,
                title="Eligibility Gate (Exclusions & Waiting Periods)",
                description="; ".join(reasons) + ". Entire claim is non-eligible.",
                amount_before=running,
                deduction=exclusion_deduction,
                amount_after=0.0,
            )
        )
        annotate_steps(steps, policy)
        return CalculationBreakdown(
            total_expense=total_expense,
            eligible_expense=0.0,
            non_eligible_expense=total_expense,
            room_rent_deduction=0.0,
            icu_deduction=0.0,
            sub_limit_deduction=0.0,
            exclusion_deduction=exclusion_deduction,
            deductible_applied=0.0,
            copayment_applied=0.0,
            sum_insured_excess=0.0,
            total_deductions=total_expense,
            estimated_insurer_payable=0.0,
            estimated_patient_oop=total_expense,
            steps=steps,
        )

    steps.append(
        CalculationStep(
            step_number=2,
            title="Eligibility Gate (Exclusions & Waiting Periods)",
            description="Treatment is not excluded and applicable waiting periods are satisfied.",
            amount_before=running,
            deduction=0.0,
            amount_after=running,
        )
    )

    # Step 3: Room Rent Limit
    room_limit = resolve_effective_room_limit(policy)
    normal_days = max(0, expenses.hospitalization_days - expenses.icu_days)
    room_rent_deduction = 0.0
    if room_limit is not None and expenses.room_charges > 0:
        allowed_room = money_round(room_limit * normal_days, 2)
        if expenses.room_charges > allowed_room:
            room_rent_deduction = money_round(expenses.room_charges - allowed_room, 2)

    after_room = money_round(running - room_rent_deduction, 2)
    steps.append(
        CalculationStep(
            step_number=3,
            title="Room Rent Cap Check",
            description=(
                f"Deducted INR {room_rent_deduction:,.2f} excess room rent."
                if room_rent_deduction > 0
                else "Room charges are within policy limit."
            ),
            amount_before=running,
            deduction=room_rent_deduction,
            amount_after=after_room,
        )
    )
    running = after_room

    # Step 4: ICU Limit
    icu_deduction = 0.0
    if policy.icu_limit_per_day is not None and expenses.icu_charges > 0:
        icu_days = max(1, expenses.icu_days)
        allowed_icu = money_round(policy.icu_limit_per_day * icu_days, 2)
        if expenses.icu_charges > allowed_icu:
            icu_deduction = money_round(expenses.icu_charges - allowed_icu, 2)

    after_icu = money_round(running - icu_deduction, 2)
    steps.append(
        CalculationStep(
            step_number=4,
            title="ICU Cap Check",
            description=(
                f"Deducted INR {icu_deduction:,.2f} excess ICU charges."
                if icu_deduction > 0
                else "ICU charges are within policy limit."
            ),
            amount_before=running,
            deduction=icu_deduction,
            amount_after=after_icu,
        )
    )
    running = after_icu

    # Step 5: Sub-limit Cap
    sub_limit_deduction = 0.0
    matched_sub = find_matching_sub_limit(policy, expenses.treatment_name)
    if matched_sub:
        _, sub_cap = matched_sub
        if running > sub_cap:
            sub_limit_deduction = money_round(running - sub_cap, 2)

    eligible_expense = money_round(running - sub_limit_deduction, 2)
    non_eligible_expense = money_round(total_expense - eligible_expense, 2)
    steps.append(
        CalculationStep(
            step_number=5,
            title="Sub-limit Cap & Eligible Expense",
            description=(
                f"Applied sub-limit deduction of INR {sub_limit_deduction:,.2f}."
                if sub_limit_deduction > 0
                else "No sub-limit deduction applied."
            ),
            amount_before=running,
            deduction=sub_limit_deduction,
            amount_after=eligible_expense,
        )
    )
    running = eligible_expense

    # Step 6: Deductible
    deductible_applied = money_round(min(running, policy.deductible_amount), 2)
    after_deductible = money_round(running - deductible_applied, 2)
    steps.append(
        CalculationStep(
            step_number=6,
            title="Policy Deductible",
            description=f"Subtracted deductible of INR {deductible_applied:,.2f}.",
            amount_before=running,
            deduction=deductible_applied,
            amount_after=after_deductible,
        )
    )
    running = after_deductible

    # Step 7: Co-payment
    copayment_applied = money_round(Decimal(str(running)) * Decimal(str(policy.co_payment_percent)) / 100)
    after_copay = money_round(running - copayment_applied, 2)
    steps.append(
        CalculationStep(
            step_number=7,
            title="Co-payment Deduction",
            description=f"Applied {policy.co_payment_percent}% co-payment (INR {copayment_applied:,.2f}).",
            amount_before=running,
            deduction=copayment_applied,
            amount_after=after_copay,
        )
    )
    running = after_copay

    # Step 8: Sum Insured Cap
    estimated_insurer_payable = money_round(min(running, policy.sum_insured), 2)
    sum_insured_excess = money_round(max(0.0, running - policy.sum_insured), 2)
    steps.append(
        CalculationStep(
            step_number=8,
            title="Sum Insured Ceiling",
            description=(
                f"Capped payout at Sum Insured (INR {policy.sum_insured:,.2f}); excess INR {sum_insured_excess:,.2f} borne by patient."
                if sum_insured_excess > 0
                else f"Admissible amount is within Sum Insured (INR {policy.sum_insured:,.2f})."
            ),
            amount_before=running,
            deduction=sum_insured_excess,
            amount_after=estimated_insurer_payable,
        )
    )

    estimated_patient_oop = money_round(total_expense - estimated_insurer_payable, 2)
    total_deductions = money_round(
        non_eligible_expense + deductible_applied + copayment_applied + sum_insured_excess,
        2,
    )

    annotate_steps(steps, policy)
    return CalculationBreakdown(
        total_expense=total_expense,
        eligible_expense=eligible_expense,
        non_eligible_expense=non_eligible_expense,
        room_rent_deduction=room_rent_deduction,
        icu_deduction=icu_deduction,
        sub_limit_deduction=sub_limit_deduction,
        exclusion_deduction=0.0,
        deductible_applied=deductible_applied,
        copayment_applied=copayment_applied,
        sum_insured_excess=sum_insured_excess,
        total_deductions=total_deductions,
        estimated_insurer_payable=estimated_insurer_payable,
        estimated_patient_oop=estimated_patient_oop,
        steps=steps,
    )
