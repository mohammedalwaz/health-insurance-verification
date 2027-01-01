"""FastAPI API routes for auth, user operations, verification, simulation, and admin."""

import hmac
from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from .auth import (
    DEMO_ADMIN_ID,
    AuthenticatedUser,
    create_access_token,
    get_current_user,
    hash_password,
    require_admin,
    verify_password,
)
from .calculator import calculate_insurance_claim
from .config import get_settings
from .cost_estimator import get_cost_estimates_for_treatment, get_treatments_with_costs
from .database import DatabaseService
from .models import (
    AdminCostUpsertRequest,
    AdminExpenseCategoryRequest,
    AdminPolicyRuleRequest,
    AdminTreatmentRequest,
    AdminUserUpdateRequest,
    LoginRequest,
    PolicyCreate,
    PolicyExtractionResponse,
    PolicyTextExtractRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ReportRequest,
    ScenarioSimulationRequest,
    ScenarioSimulationResponse,
    VerificationRequest,
    VerificationResponse,
)
from .pdf_processor import extract_text_from_pdf_bytes
from .policy_extractor import extract_policy_fields
from .policy_insights import policy_risk_points
from .report_generator import generate_pdf_report
from .rule_engine import apply_global_rules_to_policy, verify_policy_rules
from .simulator import run_scenario_simulation
from .z3_verifier import verify_with_z3

router = APIRouter(prefix="/api", tags=["Insurance Verification"])

EDUCATIONAL_DISCLAIMER = (
    "Educational Decision-Support System: These estimates and verification results do NOT "
    "represent official insurer approval or guarantee actual claim settlement."
)


def _get_db(user: Optional[AuthenticatedUser] = None) -> DatabaseService:
    return DatabaseService()


# ==========================================
# Public & Health
# ==========================================

@router.get("/health")
def health_check():
    db = _get_db()
    return {"status": "ok", "supabase_connected": db.is_connected}


@router.get("/treatments")
def list_treatments():
    """Return available treatments for hospitalization cost estimation."""
    db = _get_db()
    return {"treatments": get_treatments_with_costs(db)}


@router.get("/expense-categories")
def list_expense_categories():
    db = _get_db()
    return {"categories": db.list_expense_categories()}


@router.get("/treatments/{treatment_id}/costs")
def get_treatment_costs(treatment_id: str):
    """Return Low, Average, High illustrative Indian healthcare cost estimates."""
    db = _get_db()
    result = get_cost_estimates_for_treatment(db, treatment_id)
    if not result:
        raise HTTPException(status_code=404, detail="Treatment not found.")
    return result


# ==========================================
# Demo Authentication (Register & Login)
# ==========================================

@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register_demo_user(payload: RegisterRequest):
    """Register a normal user immediately without email confirmation."""
    settings = get_settings()
    email_norm = payload.email.strip().lower()

    if email_norm == settings.demo_admin_email.lower():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email is reserved for the system administrator.",
        )

    db = _get_db()
    existing = db.get_user_for_login(email_norm)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Please sign in.",
        )

    pw_hash = hash_password(payload.password)
    created = db.create_demo_user(payload.full_name, email_norm, pw_hash)
    token = create_access_token(str(created["id"]), created["email"], "user")
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": str(created["id"]),
            "email": created["email"],
            "full_name": created["full_name"],
            "role": "user",
            "is_active": True,
        },
    }


@router.post("/auth/login")
def login_demo_user(payload: LoginRequest):
    """Authenticate either the fixed demo administrator or a registered normal user."""
    settings = get_settings()
    email_norm = payload.email.strip().lower()

    # 1. Fixed Demo Administrator check
    if email_norm == settings.demo_admin_email.lower():
        if not hmac.compare_digest(payload.password, settings.demo_admin_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        token = create_access_token(DEMO_ADMIN_ID, settings.demo_admin_email, "admin")
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": DEMO_ADMIN_ID,
                "email": settings.demo_admin_email,
                "full_name": settings.demo_admin_name,
                "role": "admin",
                "is_active": True,
            },
        }

    # 2. Normal user (or DB-promoted admin) check
    db = _get_db()
    user_row = db.get_user_for_login(email_norm)
    if not user_row or not verify_password(payload.password, user_row.get("password_hash")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user_row.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated by an administrator.",
        )

    token = create_access_token(str(user_row["id"]), user_row["email"], user_row["role"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": str(user_row["id"]),
            "email": user_row["email"],
            "full_name": user_row["full_name"],
            "role": user_row["role"],
            "is_active": True,
        },
    }


# ==========================================
# Authenticated User Profile & Account
# ==========================================

@router.get("/auth/me")
def get_me(user: AuthenticatedUser = Depends(get_current_user)):
    """Return authoritative authenticated user profile and role from Supabase."""
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "is_active": user.is_active,
    }


@router.put("/auth/profile")
def update_my_profile(
    payload: ProfileUpdateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
):
    db = _get_db(user)
    return db.update_user_profile(user.id, payload.full_name)


# ==========================================
# User Policy, Verification, Simulation, PDF
# ==========================================

@router.post("/policies/extract-text", response_model=PolicyExtractionResponse)
def extract_policy_from_text(
    payload: PolicyTextExtractRequest,
    user: AuthenticatedUser = Depends(get_current_user),
):
    """Extract policy fields from text (extracted in browser via PDF.js or pasted manually)."""
    extracted, unavailable, notes, sources, conflicts = extract_policy_fields(payload.raw_text)
    return PolicyExtractionResponse(
        extracted=extracted,
        unavailable_fields=unavailable,
        confidence_notes=notes,
        field_sources=sources,
        conflicts=conflicts,
        text_length=len(payload.raw_text),
    )


@router.post("/policies/extract-pdf", response_model=PolicyExtractionResponse)
async def extract_policy_from_pdf(
    file: UploadFile = File(...),
    user: AuthenticatedUser = Depends(get_current_user),
):
    """Backend fallback endpoint to extract text and fields directly from an uploaded PDF."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
    pdf_bytes = await file.read()
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail="Uploaded PDF is empty.")
    raw_text, num_pages, likely_scanned = extract_text_from_pdf_bytes(pdf_bytes)
    if likely_scanned or len(raw_text) < 10:
        raise HTTPException(
            status_code=422,
            detail=(
                "This PDF appears to be a scanned image with no selectable text. "
                "Please run OCR on the PDF or paste the policy text into the text box below."
            ),
        )
    extracted, unavailable, notes, sources, conflicts = extract_policy_fields(raw_text)
    return PolicyExtractionResponse(
        extracted=extracted,
        unavailable_fields=unavailable,
        confidence_notes=notes,
        field_sources=sources,
        conflicts=conflicts,
        text_length=len(raw_text),
        num_pages=num_pages,
    )


def policy_storage_payload(policy):
    data = policy.model_dump()
    # The existing live columns are NOT NULL. Track unknowns explicitly in JSON
    # and restore them at the API boundary without a database migration.
    numeric_fields = ("waiting_period_days", "ped_waiting_period_months", "co_payment_percent",
                      "deductible_amount", "pre_hospitalization_days", "post_hospitalization_days")
    unknown = [field for field in numeric_fields if data[field] is None]
    for field in unknown:
        data[field] = 0
    metadata = {"field_sources": data.pop("field_sources"), "conditions": data.pop("conditions"),
                "disease_waiting_periods": data.pop("disease_waiting_periods"), "unknown_fields": unknown}
    data["raw_extracted_fields"] = {**data.get("raw_extracted_fields", {}), "_healthguard": metadata}
    return data


def restore_policy_metadata(row):
    if not row:
        return row
    meta = (row.get("raw_extracted_fields") or {}).get("_healthguard", {})
    return {**row, **{field: None for field in meta.get("unknown_fields", [])},
            "field_sources": meta.get("field_sources", {}), "conditions": meta.get("conditions", []),
            "disease_waiting_periods": meta.get("disease_waiting_periods", {})}


@router.post("/policies/risks")
def preview_policy_risks(policy: PolicyCreate):
    return {"risk_points": policy_risk_points(policy)}


@router.post("/policies")
def create_policy(
    policy: PolicyCreate,
    user: AuthenticatedUser = Depends(get_current_user),
):
    """Save a verified/edited policy owned by the authenticated user."""
    db = _get_db(user)
    try:
        return restore_policy_metadata(db.create_policy(policy_storage_payload(policy), user_id=user.id))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.put("/policies/{policy_id}")
def update_policy(
    policy_id: str,
    policy: PolicyCreate,
    user: AuthenticatedUser = Depends(get_current_user),
):
    """Update an existing policy owned by the authenticated user."""
    db = _get_db(user)
    try:
        return restore_policy_metadata(db.update_policy(policy_id, policy_storage_payload(policy), user_id=user.id))
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/policies")
def list_my_policies(user: AuthenticatedUser = Depends(get_current_user)):
    db = _get_db(user)
    return {"policies": [restore_policy_metadata(row) for row in db.list_policies(user_id=user.id)]}


@router.get("/policies/{policy_id}")
def get_policy(
    policy_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
):
    db = _get_db(user)
    policy = db.get_policy(policy_id)
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found.")
    if policy.get("user_id") != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="Access denied.")
    rules = db.get_policy_rules(policy_id)
    return {"policy": restore_policy_metadata(policy), "rules": rules}


@router.post("/verify", response_model=VerificationResponse)
def verify_and_calculate(
    req: VerificationRequest,
    user: AuthenticatedUser = Depends(get_current_user),
):
    """Run rule verification (with active admin global rules), calculation, and Z3 Solver."""
    db = _get_db(user)
    global_rules = db.list_global_rules(active_only=True) if db.is_connected and req.use_illustrative_baselines else []
    effective_policy, global_notes = apply_global_rules_to_policy(req.policy, global_rules)
    try:
        effective_policy.require_calculable(req.expenses)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    rule_results = verify_policy_rules(effective_policy, req.expenses, global_rule_notes=global_notes)
    calc = calculate_insurance_claim(effective_policy, req.expenses)
    z3_res = verify_with_z3(effective_policy, calc)

    simulation_id = None
    if req.save_simulation and db.is_connected:
        try:
            saved = db.save_simulation(
                {
                    "policy_id": req.policy_id,
                    "treatment_id": req.expenses.treatment_id,
                    "treatment_name": req.expenses.treatment_name,
                    "hospitalization_days": req.expenses.hospitalization_days,
                    "room_category": req.expenses.room_category,
                    "input_expenses": req.expenses.model_dump(),
                    "total_expense": calc.total_expense,
                    "eligible_expense": calc.eligible_expense,
                    "non_eligible_expense": calc.non_eligible_expense,
                    "estimated_insurer_payable": calc.estimated_insurer_payable,
                    "estimated_patient_oop": calc.estimated_patient_oop,
                    "deductions_breakdown": [s.model_dump() for s in calc.steps],
                    "verification_results": [r.model_dump() for r in rule_results],
                    "z3_status": z3_res.status,
                    "z3_explanation": z3_res.explanation,
                },
                user_id=user.id,
            )
            simulation_id = saved.get("id")
        except Exception:
            simulation_id = None

    return VerificationResponse(
        simulation_id=simulation_id,
        rule_results=rule_results,
        calculation=calc,
        z3_verification=z3_res,
        disclaimer=EDUCATIONAL_DISCLAIMER,
        risk_points=policy_risk_points(effective_policy),
    )


@router.post("/simulate", response_model=ScenarioSimulationResponse)
def simulate_scenarios(
    req: ScenarioSimulationRequest,
    user: AuthenticatedUser = Depends(get_current_user),
):
    """Simulate Low, Average, and High hospitalization cost scenarios."""
    db = _get_db(user)
    global_rules = db.list_global_rules(active_only=True) if db.is_connected and req.use_illustrative_baselines else []
    effective_policy, _ = apply_global_rules_to_policy(req.policy, global_rules)
    effective_req = req.model_copy(update={"policy": effective_policy})
    try:
        return run_scenario_simulation(db, effective_req)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/simulations")
def list_my_simulations(user: AuthenticatedUser = Depends(get_current_user)):
    db = _get_db(user)
    return {"simulations": db.list_simulations(user_id=user.id)}


@router.post("/reports/pdf")
def download_pdf_report(
    payload: ReportRequest,
    user: AuthenticatedUser = Depends(get_current_user),
):
    """Generate and return a downloadable PDF verification & simulation report."""
    pdf_bytes = generate_pdf_report(payload)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="insurance-verification-report.pdf"'},
    )


# ==========================================
# Administrator Endpoints (Strictly Protected)
# ==========================================

@router.get("/admin/dashboard")
def admin_dashboard_stats(admin: AuthenticatedUser = Depends(require_admin)):
    db = _get_db(admin)
    return db.admin_get_dashboard_stats()


@router.get("/admin/users")
def admin_list_users(
    search: Optional[str] = Query(default=None),
    admin: AuthenticatedUser = Depends(require_admin),
):
    db = _get_db(admin)
    return {"users": db.admin_list_users(search=search)}


@router.patch("/admin/users/{user_id}")
def admin_update_user(
    user_id: str,
    payload: AdminUserUpdateRequest,
    admin: AuthenticatedUser = Depends(require_admin),
):
    if user_id == admin.id and payload.is_active is False:
        raise HTTPException(status_code=400, detail="Administrators cannot deactivate their own account.")
    if user_id == admin.id and payload.role == "user":
        raise HTTPException(status_code=400, detail="Administrators cannot demote themselves.")
    db = _get_db(admin)
    try:
        return db.admin_update_user(user_id, payload.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/admin/treatments")
def admin_create_treatment(
    payload: AdminTreatmentRequest,
    admin: AuthenticatedUser = Depends(require_admin),
):
    db = _get_db(admin)
    try:
        return db.admin_create_treatment(payload.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/admin/treatments/{treatment_id}")
def admin_update_treatment(
    treatment_id: str,
    payload: AdminTreatmentRequest,
    admin: AuthenticatedUser = Depends(require_admin),
):
    db = _get_db(admin)
    try:
        return db.admin_update_treatment(treatment_id, payload.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/admin/treatments/{treatment_id}")
def admin_delete_treatment(
    treatment_id: str,
    admin: AuthenticatedUser = Depends(require_admin),
):
    db = _get_db(admin)
    db.admin_delete_treatment(treatment_id)
    return {"deleted": True}


@router.post("/admin/expense-categories")
def admin_create_expense_category(
    payload: AdminExpenseCategoryRequest,
    admin: AuthenticatedUser = Depends(require_admin),
):
    db = _get_db(admin)
    try:
        return db.admin_create_expense_category(payload.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/admin/costs")
def admin_upsert_cost(
    payload: AdminCostUpsertRequest,
    admin: AuthenticatedUser = Depends(require_admin),
):
    db = _get_db(admin)
    try:
        return db.admin_upsert_hospital_cost(payload.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/admin/rules")
def admin_list_global_rules(admin: AuthenticatedUser = Depends(require_admin)):
    db = _get_db(admin)
    return {"rules": db.list_global_rules(active_only=False)}


@router.post("/admin/rules")
def admin_create_global_rule(
    payload: AdminPolicyRuleRequest,
    admin: AuthenticatedUser = Depends(require_admin),
):
    db = _get_db(admin)
    try:
        return db.admin_create_global_rule(payload.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/admin/rules/{rule_id}")
def admin_update_global_rule(
    rule_id: str,
    payload: AdminPolicyRuleRequest,
    admin: AuthenticatedUser = Depends(require_admin),
):
    db = _get_db(admin)
    try:
        return db.admin_update_global_rule(rule_id, payload.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/admin/rules/{rule_id}")
def admin_delete_global_rule(
    rule_id: str,
    admin: AuthenticatedUser = Depends(require_admin),
):
    db = _get_db(admin)
    db.admin_delete_global_rule(rule_id)
    return {"deleted": True}


@router.get("/admin/verifications")
def admin_monitor_verifications(
    search: Optional[str] = Query(default=None),
    z3_status: Optional[str] = Query(default=None),
    admin: AuthenticatedUser = Depends(require_admin),
):
    db = _get_db(admin)
    return db.admin_list_verifications(search=search, z3_status=z3_status)


@router.get("/admin/policies")
def admin_monitor_policies(admin: AuthenticatedUser = Depends(require_admin)):
    db = _get_db(admin)
    return {"policies": db.admin_list_all_policies()}


@router.get("/admin/analytics")
def admin_analytics(
    days: int = Query(default=90, ge=7, le=365),
    admin: AuthenticatedUser = Depends(require_admin),
):
    db = _get_db(admin)
    return db.admin_get_analytics(days=days)
