"""Automated tests for extraction, rule engine, calculation, Z3 solver, auth, and RBAC."""

from fastapi.testclient import TestClient
from app.auth import AuthenticatedUser, get_current_user
from app.calculator import calculate_insurance_claim
from app.main import app
from app.models import CalculationBreakdown, ExpenseInput, PolicyCreate
from app.policy_extractor import extract_policy_fields
from app.rule_engine import apply_global_rules_to_policy, verify_policy_rules
from app.z3_verifier import verify_with_z3

client = TestClient(app)


def _mock_user(role: str = "user") -> AuthenticatedUser:
    return AuthenticatedUser(
        id="00000000-0000-0000-0000-000000000001",
        email=f"{role}@example.com",
        full_name=f"Test {role.title()}",
        role=role,
        is_active=True,
        access_token="",
    )


def _sample_policy(**overrides) -> PolicyCreate:
    base = {
        "policyholder_name": "Aarav Sharma",
        "policy_name": "Optima Restore",
        "insurer_name": "HDFC ERGO",
        "policy_number": "POL-2026-9981",
        "sum_insured": 500000.0,
        "room_rent_limit_per_day": 5000.0,
        "icu_limit_per_day": 10000.0,
        "waiting_period_days": 30,
        "ped_waiting_period_months": 24,
        "co_payment_percent": 10.0,
        "deductible_amount": 5000.0,
        "exclusions": ["Cosmetic / Aesthetic Surgery"],
        "sub_limits": {"Cataract": 40000.0},
    }
    base.update(overrides)
    return PolicyCreate(**base)


def _sample_expenses(**overrides) -> ExpenseInput:
    base = {
        "treatment_name": "Appendectomy (Laparoscopic)",
        "hospitalization_days": 3,
        "icu_days": 0,
        "room_category": "Single Private",
        "policy_tenure_days": 400,
        "is_pre_existing_condition": False,
        "room_charges": 21000.0,
        "icu_charges": 0.0,
        "surgery_charges": 40000.0,
        "medicines": 12000.0,
        "tests": 8000.0,
        "doctor_fees": 8000.0,
        "nursing_charges": 5000.0,
        "other_expenses": 3000.0,
    }
    base.update(overrides)
    return ExpenseInput(**base)


def test_policy_extraction_marks_missing_fields_unavailable():
    sample_text = """
    Insurer: Star Health
    Policy Name: Family Health Optima
    Sum Insured: Rs. 5,00,000
    Initial Waiting Period: 30 days
    Co-payment: 10%
    """
    extracted, unavailable, _ = extract_policy_fields(sample_text)
    assert extracted["insurer_name"] == "Star Health"
    assert extracted["sum_insured"] == 500000.0
    assert extracted["waiting_period_days"] == 30
    assert extracted["co_payment_percent"] == 10.0
    assert extracted["deductible_amount"] is None
    assert "deductible_amount" in unavailable


def test_calculation_and_z3_sat():
    policy = _sample_policy()
    expenses = _sample_expenses()
    rules = verify_policy_rules(policy, expenses)
    calc = calculate_insurance_claim(policy, expenses)
    z3_res = verify_with_z3(policy, calc)

    assert calc.total_expense == 97000.0
    assert calc.room_rent_deduction == 6000.0
    assert calc.eligible_expense == 91000.0
    assert calc.deductible_applied == 5000.0
    assert calc.copayment_applied == 8600.0
    assert calc.estimated_insurer_payable == 77400.0
    assert calc.estimated_patient_oop == 19600.0
    assert z3_res.status == "SAT"
    assert any(r.rule_code == "ROOM_RENT_LIMIT" and r.status == "FAIL" for r in rules)


def test_z3_detects_unsat_on_invalid_payout():
    policy = _sample_policy(sum_insured=50000.0)
    bad_calc = CalculationBreakdown(
        total_expense=100000.0,
        eligible_expense=100000.0,
        non_eligible_expense=0.0,
        room_rent_deduction=0.0,
        icu_deduction=0.0,
        sub_limit_deduction=0.0,
        exclusion_deduction=0.0,
        deductible_applied=0.0,
        copayment_applied=0.0,
        sum_insured_excess=0.0,
        total_deductions=0.0,
        estimated_insurer_payable=80000.0,
        estimated_patient_oop=20000.0,
        steps=[],
    )
    z3_res = verify_with_z3(policy, bad_calc)
    assert z3_res.status == "UNSAT"
    assert len(z3_res.conflicting_constraints) > 0


def test_global_rules_sync_with_policy():
    policy = _sample_policy(room_rent_limit_per_day=None, co_payment_percent=0.0)
    global_rules = [
        {"rule_code": "GLOBAL_ROOM_RENT", "threshold_value": 4000.0, "is_active": True},
        {"rule_code": "GLOBAL_CO_PAYMENT", "threshold_value": 15.0, "is_active": True},
    ]
    eff, notes = apply_global_rules_to_policy(policy, global_rules)
    assert eff.room_rent_limit_per_day == 4000.0
    assert eff.co_payment_percent == 15.0
    assert len(notes) == 2


def test_auth_and_rbac_enforced():
    app.dependency_overrides.clear()
    assert client.get("/api/policies").status_code == 401
    assert client.get("/api/admin/dashboard").status_code == 401

    app.dependency_overrides[get_current_user] = lambda: _mock_user("user")
    assert client.get("/api/admin/dashboard").status_code == 403
    assert client.get("/api/admin/users").status_code == 403
    assert client.get("/api/admin/rules").status_code == 403
    app.dependency_overrides.clear()


def test_api_health_and_treatments_from_supabase():
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["supabase_connected"] is True

    r_tr = client.get("/api/treatments")
    assert r_tr.status_code == 200
    assert len(r_tr.json()["treatments"]) >= 8


def test_api_verify_and_pdf_report_authenticated():
    app.dependency_overrides[get_current_user] = lambda: _mock_user("user")
    try:
        policy = _sample_policy().model_dump()
        expenses = _sample_expenses().model_dump()
        res = client.post(
            "/api/verify",
            json={"policy": policy, "expenses": expenses, "save_simulation": False},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["z3_verification"]["status"] == "SAT"

        pdf_res = client.post(
            "/api/reports/pdf",
            json={"policy": policy, "expenses": expenses, "verification": data},
        )
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content[:4] == b"%PDF"
    finally:
        app.dependency_overrides.clear()
