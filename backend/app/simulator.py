"""Scenario simulation engine for Low, Average, and High hospitalization costs."""

from typing import Dict, List
from .calculator import calculate_insurance_claim
from .cost_estimator import ILLUSTRATIVE_DISCLAIMER, get_cost_estimates_for_treatment
from .database import DatabaseService
from .models import (
    ExpenseInput,
    ScenarioItem,
    ScenarioSimulationRequest,
    ScenarioSimulationResponse,
)
from .rule_engine import verify_policy_rules
from .z3_verifier import verify_with_z3
from .policy_insights import policy_risk_points


def run_scenario_simulation(
    db: DatabaseService, req: ScenarioSimulationRequest
) -> ScenarioSimulationResponse:
    """Run Low, Average, and High cost scenarios through rules, calculator, and Z3."""
    estimates = get_cost_estimates_for_treatment(db, req.treatment_id)
    if not estimates:
        raise ValueError(f"Treatment {req.treatment_id} not found.")

    treatment = estimates["treatment"]
    categories = estimates["categories"]
    stay_days = max(1, int(treatment.get("typical_stay_days") or 3))
    icu_days = max(0, int(treatment.get("typical_icu_days") or 0))

    scenarios: List[ScenarioItem] = []
    tier_map = [
        ("Low", "low_estimate"),
        ("Average", "average_estimate"),
        ("High", "high_estimate"),
    ]

    for label, field in tier_map:
        by_cat: Dict[str, float] = {c["category_code"]: float(c[field]) for c in categories}
        exp_input = ExpenseInput(
            treatment_name=treatment["name"],
            treatment_id=req.treatment_id,
            hospitalization_days=stay_days,
            icu_days=icu_days,
            room_category=req.room_category,
            policy_tenure_days=req.policy_tenure_days,
            is_pre_existing_condition=req.is_pre_existing_condition,
            room_charges=by_cat.get("room_charges", 0.0),
            icu_charges=by_cat.get("icu_charges", 0.0),
            surgery_charges=by_cat.get("surgery", 0.0),
            medicines=by_cat.get("medicines", 0.0),
            tests=by_cat.get("diagnostic_tests", 0.0),
            doctor_fees=by_cat.get("doctor_consultation", 0.0),
            nursing_charges=by_cat.get("nursing_charges", 0.0),
            other_expenses=by_cat.get("other_expenses", 0.0),
            additional_expenses={code: value for code, value in by_cat.items() if code not in {
                "room_charges", "icu_charges", "surgery", "medicines", "diagnostic_tests",
                "doctor_consultation", "nursing_charges", "other_expenses"}},
        )
        req.policy.require_calculable(exp_input)
        rules = verify_policy_rules(req.policy, exp_input)
        calc = calculate_insurance_claim(req.policy, exp_input)
        z3_res = verify_with_z3(req.policy, calc)

        scenarios.append(
            ScenarioItem(
                scenario_name=label,
                total_expense=calc.total_expense,
                eligible_expense=calc.eligible_expense,
                estimated_insurer_payable=calc.estimated_insurer_payable,
                estimated_patient_oop=calc.estimated_patient_oop,
                total_deductions=calc.total_deductions,
                z3_status=z3_res.status,
                expenses_by_category=by_cat,
                rule_results=rules,
                calculation=calc,
            )
        )

    return ScenarioSimulationResponse(
        treatment_name=treatment["name"],
        is_illustrative=True,
        disclaimer=ILLUSTRATIVE_DISCLAIMER,
        scenarios=scenarios,
        risk_points=policy_risk_points(req.policy),
    )
