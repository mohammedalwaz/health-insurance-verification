"""Automated tests for demo auth, RBAC, extraction, rule engine, Z3 solver, and API."""

import uuid
from fastapi.testclient import TestClient
from app.auth import AuthenticatedUser, get_current_user, hash_password, verify_password
from app.calculator import calculate_insurance_claim
from app.config import get_settings
from app.database import DatabaseService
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


def test_password_hashing_and_verification():
    hashed = hash_password("Secret@123")
    assert hashed.startswith("pbkdf2_sha256$")
    assert hashed != "Secret@123"
    assert verify_password("Secret@123", hashed) is True
    assert verify_password("WrongPass", hashed) is False


def test_fixed_admin_login_and_rbac():
    settings = get_settings()

    # Wrong admin password rejected
    bad_res = client.post(
        "/api/auth/login",
        json={"email": settings.demo_admin_email, "password": "WrongPassword"},
    )
    assert bad_res.status_code == 401

    # Correct admin password returns JWT & admin role
    ok_res = client.post(
        "/api/auth/login",
        json={"email": settings.demo_admin_email, "password": settings.demo_admin_password},
    )
    assert ok_res.status_code == 200
    body = ok_res.json()
    assert body["user"]["role"] == "admin"
    admin_headers = {"Authorization": f"Bearer {body['access_token']}"}

    # Admin can access all 6 admin sections
    assert client.get("/api/admin/dashboard", headers=admin_headers).status_code == 200
    assert client.get("/api/admin/users", headers=admin_headers).status_code == 200
    assert client.get("/api/admin/rules", headers=admin_headers).status_code == 200
    assert client.get("/api/admin/verifications", headers=admin_headers).status_code == 200
    assert client.get("/api/admin/policies", headers=admin_headers).status_code == 200
    assert client.get("/api/admin/analytics", headers=admin_headers).status_code == 200


def test_demo_user_registration_login_duplicate_and_isolation():
    unique_email = f"student_{uuid.uuid4().hex[:8]}@gmail.com"
    db = DatabaseService()
    created_id = None
    try:
        # Register new demo user without email confirmation
        reg = client.post(
            "/api/auth/register",
            json={
                "full_name": "Demo Student",
                "email": unique_email,
                "password": "User@12345",
                "confirm_password": "User@12345",
            },
        )
        assert reg.status_code == 201
        reg_data = reg.json()
        assert reg_data["user"]["role"] == "user"
        created_id = reg_data["user"]["id"]
        user_headers = {"Authorization": f"Bearer {reg_data['access_token']}"}

        # Duplicate email rejected
        dup = client.post(
            "/api/auth/register",
            json={
                "full_name": "Duplicate Student",
                "email": unique_email,
                "password": "User@12345",
                "confirm_password": "User@12345",
            },
        )
        assert dup.status_code == 409

        # Immediate login works
        login_res = client.post(
            "/api/auth/login",
            json={"email": unique_email, "password": "User@12345"},
        )
        assert login_res.status_code == 200
        assert login_res.json()["user"]["role"] == "user"

        # Normal user cannot access admin endpoints
        assert client.get("/api/admin/dashboard", headers=user_headers).status_code == 403
        assert client.get("/api/admin/users", headers=user_headers).status_code == 403
        assert client.get("/api/admin/rules", headers=user_headers).status_code == 403

        # Normal user can access /api/auth/me and /api/policies
        me = client.get("/api/auth/me", headers=user_headers)
        assert me.status_code == 200
        assert me.json()["email"] == unique_email
        assert client.get("/api/policies", headers=user_headers).status_code == 200
    finally:
        if created_id and db.client:
            db.client.table("user_profiles").delete().eq("id", created_id).execute()


def test_policy_extraction_marks_missing_fields_unavailable():
    sample_text = """
    Insurer: Star Health
    Policy Name: Family Health Optima
    Sum Insured: Rs. 5,00,000
    Initial Waiting Period: 30 days
    Co-payment: 10%
    """
    extracted, unavailable, _, _, _ = extract_policy_fields(sample_text)
    assert extracted["insurer_name"] == "Star Health and Allied Insurance"
    assert extracted["policy_name"] == "Family Health Optima"
    assert extracted["sum_insured"] == 500000.0
    assert extracted["waiting_period_days"] == 30
    assert extracted["co_payment_percent"] == 10.0
    assert extracted["deductible_amount"] is None
    assert "deductible_amount" in unavailable


def test_multi_insurer_identification_never_defaults_to_star_health():
    hdfc_text = """--- Page 1 ---
    HDFC ERGO General Insurance Company Limited
    Policy Name: Optima Restore
    Policyholder Name: Priya Nair
    Sum Insured: Rs. 10,00,000
    Room Rent: At Actuals (No Capping)
    Initial Waiting Period: 30 days
    Pre-Existing Disease Waiting Period: 36 months
    Co-payment: 0%
    --- Page 2 ---
    Exclusions: Cosmetic surgery, dental treatment.
    Cataract sub-limit: Rs. 40,000 per eye.
    """
    ext_hdfc, unavail_hdfc, _, sources_hdfc, _ = extract_policy_fields(hdfc_text)
    assert ext_hdfc["insurer_name"] == "HDFC ERGO General Insurance"
    assert ext_hdfc["policy_name"] == "Optima Restore"
    assert ext_hdfc["sum_insured"] == 1000000.0
    assert ext_hdfc["ped_waiting_period_months"] == 36
    assert ext_hdfc["co_payment_percent"] == 0.0
    assert "room_rent_limit_per_day" not in unavail_hdfc
    assert ext_hdfc["sub_limits"].get("Cataract") == 40000.0
    assert sources_hdfc["insurer_name"]["page"] == 1

    niva_text = """--- Page 1 ---
    Niva Bupa Health Insurance
    Plan Name: ReAssure 2.0
    Sum Insured: 15 Lakhs
    Waiting Period: 30 days
    PED Waiting Period: 2 years
    Co-payment: 20%
    Deductible: Rs. 25,000
    """
    ext_niva, _, _, _, _ = extract_policy_fields(niva_text)
    assert ext_niva["insurer_name"] == "Niva Bupa Health Insurance"
    assert ext_niva["policy_name"] == "ReAssure 2.0"
    assert ext_niva["sum_insured"] == 1500000.0
    assert ext_niva["ped_waiting_period_months"] == 24
    assert ext_niva["co_payment_percent"] == 20.0
    assert ext_niva["deductible_amount"] == 25000.0

    unknown_text = "Generic document with no company name and no sum insured."
    ext_unk, unavail_unk, _, _, _ = extract_policy_fields(unknown_text)
    assert ext_unk["insurer_name"] is None
    assert "insurer_name" in unavail_unk
    assert "sum_insured" in unavail_unk


def test_real_pdf_upload_extraction_endpoint():
    from io import BytesIO
    from reportlab.pdfgen import canvas

    buf = BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 750, "ICICI Lombard General Insurance")
    c.drawString(72, 730, "Policy Name: Elevate Health Plan")
    c.drawString(72, 710, "Sum Insured: Rs. 7,50,000")
    c.drawString(72, 690, "Room Rent Limit: Rs. 7,500 per day")
    c.drawString(72, 670, "Co-payment: 10%")
    c.showPage()
    c.save()

    app.dependency_overrides[get_current_user] = lambda: _mock_user("user")
    try:
        res = client.post(
            "/api/policies/extract-pdf",
            files={"file": ("icici_elevate.pdf", buf.getvalue(), "application/pdf")},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["extracted"]["insurer_name"] == "ICICI Lombard General Insurance"
        assert data["extracted"]["policy_name"] == "Elevate Health Plan"
        assert data["extracted"]["sum_insured"] == 750000.0
        assert data["extracted"]["room_rent_limit_per_day"] == 7500.0
        assert data["extracted"]["co_payment_percent"] == 10.0
    finally:
        app.dependency_overrides.clear()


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
