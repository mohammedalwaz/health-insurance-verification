"""Genuine formal constraint verification using the Python Z3 SMT Solver."""

from typing import Dict, List
from z3 import Real, RealVal, Solver, sat, unsat
from .models import CalculationBreakdown, PolicyCreate, Z3VerificationResult


def verify_with_z3(policy: PolicyCreate, calc: CalculationBreakdown) -> Z3VerificationResult:
    """
    Mathematically model and verify financial & policy invariants using Z3 Solver.
    Uses assert_and_track so UNSAT cores identify exact conflicting constraints.
    """
    solver = Solver()

    # Symbolic real variables
    total_expense = Real("total_expense")
    eligible_expense = Real("eligible_expense")
    non_eligible_expense = Real("non_eligible_expense")
    insurer_payable = Real("insurer_payable")
    patient_oop = Real("patient_oop")
    sum_insured = Real("sum_insured")
    deductible = Real("deductible_applied")
    copayment = Real("copayment_applied")
    sum_insured_excess = Real("sum_insured_excess")

    # Bind exact rational values (string representation avoids float precision drift)
    solver.assert_and_track(total_expense == RealVal(f"{calc.total_expense:.2f}"), "BIND_total_expense")
    solver.assert_and_track(eligible_expense == RealVal(f"{calc.eligible_expense:.2f}"), "BIND_eligible_expense")
    solver.assert_and_track(non_eligible_expense == RealVal(f"{calc.non_eligible_expense:.2f}"), "BIND_non_eligible_expense")
    solver.assert_and_track(insurer_payable == RealVal(f"{calc.estimated_insurer_payable:.2f}"), "BIND_insurer_payable")
    solver.assert_and_track(patient_oop == RealVal(f"{calc.estimated_patient_oop:.2f}"), "BIND_patient_oop")
    solver.assert_and_track(sum_insured == RealVal(f"{policy.sum_insured:.2f}"), "BIND_sum_insured")
    solver.assert_and_track(deductible == RealVal(f"{calc.deductible_applied:.2f}"), "BIND_deductible")
    solver.assert_and_track(copayment == RealVal(f"{calc.copayment_applied:.2f}"), "BIND_copayment")
    solver.assert_and_track(sum_insured_excess == RealVal(f"{calc.sum_insured_excess:.2f}"), "BIND_sum_insured_excess")

    # Formal mathematical & policy invariants
    tracked_constraints = [
        ("C1_non_negative_total", total_expense >= 0, "Total expense >= 0"),
        ("C2_eligible_non_negative", eligible_expense >= 0, "Eligible expense >= 0"),
        ("C3_eligible_within_total", eligible_expense <= total_expense, "Eligible expense <= Total expense"),
        ("C4_non_eligible_reconciles", eligible_expense + non_eligible_expense == total_expense, "Eligible + Non-eligible == Total expense"),
        ("C5_insurer_non_negative", insurer_payable >= 0, "Insurer payable >= 0"),
        ("C6_insurer_within_sum_insured", insurer_payable <= sum_insured, "Insurer payable <= Sum Insured"),
        ("C7_insurer_within_eligible", insurer_payable <= eligible_expense, "Insurer payable <= Eligible expense"),
        ("C8_oop_non_negative", patient_oop >= 0, "Patient out-of-pocket >= 0"),
        ("C9_full_reconciliation", insurer_payable + patient_oop == total_expense, "Insurer payable + Patient OOP == Total expense"),
        ("C10_deductions_reconcile", non_eligible_expense + deductible + copayment + sum_insured_excess == patient_oop, "Sum of deductions == Patient OOP"),
    ]

    constraints_checked: List[str] = []
    for label, expr, desc in tracked_constraints:
        solver.assert_and_track(expr, label)
        constraints_checked.append(f"{label}: {desc}")

    status_raw = solver.check()

    if status_raw == sat:
        model = solver.model()
        solver_model: Dict[str, str] = {
            "total_expense": str(model.evaluate(total_expense)),
            "eligible_expense": str(model.evaluate(eligible_expense)),
            "insurer_payable": str(model.evaluate(insurer_payable)),
            "patient_oop": str(model.evaluate(patient_oop)),
            "sum_insured": str(model.evaluate(sum_insured)),
        }
        return Z3VerificationResult(
            status="SAT",
            constraints_checked=constraints_checked,
            conflicting_constraints=[],
            explanation=(
                "Z3 Solver returned SAT: All 10 formal financial and policy constraints are "
                "mathematically satisfied simultaneously."
            ),
            solver_model=solver_model,
        )

    if status_raw == unsat:
        core = [str(c) for c in solver.unsat_core()]
        return Z3VerificationResult(
            status="UNSAT",
            constraints_checked=constraints_checked,
            conflicting_constraints=core,
            explanation=(
                "Z3 Solver returned UNSAT: One or more financial/policy constraints conflict. "
                f"Conflicting tracked assertions: {', '.join(core)}."
            ),
            solver_model=None,
        )

    return Z3VerificationResult(
        status="UNKNOWN",
        constraints_checked=constraints_checked,
        conflicting_constraints=[],
        explanation="Z3 Solver returned UNKNOWN: Could not determine satisfiability within solver limits.",
        solver_model=None,
    )
