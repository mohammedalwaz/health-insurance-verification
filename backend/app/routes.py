"""FastAPI API routes for policy extraction, verification, simulation, and reporting."""

from fastapi import APIRouter, File, HTTPException, Response, UploadFile
from .calculator import calculate_insurance_claim
from .cost_estimator import get_cost_estimates_for_treatment, get_treatments_with_costs
from .database import DatabaseService
from .models import (
    PolicyCreate,
    PolicyExtractionResponse,
    PolicyTextExtractRequest,
    ReportRequest,
    ScenarioSimulationRequest,
    ScenarioSimulationResponse,
    VerificationRequest,
    VerificationResponse,
)
from .pdf_processor import extract_text_from_pdf_bytes
from .policy_extractor import extract_policy_fields
from .report_generator import generate_pdf_report
from .rule_engine import verify_policy_rules
from .simulator import run_scenario_simulation
from .z3_verifier import verify_with_z3

router = APIRouter(prefix="/api", tags=["Insurance Verification"])

EDUCATIONAL_DISCLAIMER = (
    "Educational Decision-Support System: These estimates and verification results do NOT "
    "represent official insurer approval or guarantee actual claim settlement."
)


def _get_db() -> DatabaseService:
    return DatabaseService()


@router.get("/health")
def health_check():
    db = _get_db()
    return {"status": "ok", "supabase_connected": db.is_connected}


@router.post("/policies/extract-text", response_model=PolicyExtractionResponse)
def extract_policy_from_text(payload: PolicyTextExtractRequest):
    """Extract policy fields from text (extracted in browser via PDF.js)."""
    extracted, unavailable, notes = extract_policy_fields(payload.raw_text)
    return PolicyExtractionResponse(
        extracted=extracted,
        unavailable_fields=unavailable,
        confidence_notes=notes,
        text_length=len(payload.raw_text),
    )


@router.post("/policies/extract-pdf", response_model=PolicyExtractionResponse)
async def extract_policy_from_pdf(file: UploadFile = File(...)):
    """Backend fallback endpoint to extract text and fields directly from an uploaded PDF."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
    pdf_bytes = await file.read()
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail="Uploaded PDF is empty.")
    raw_text = extract_text_from_pdf_bytes(pdf_bytes)
    if len(raw_text) < 10:
        raise HTTPException(
            status_code=422,
            detail="Could not extract readable text from this PDF (it may be a scanned image).",
        )
    extracted, unavailable, notes = extract_policy_fields(raw_text)
    return PolicyExtractionResponse(
        extracted=extracted,
        unavailable_fields=unavailable,
        confidence_notes=notes,
        text_length=len(raw_text),
    )


@router.post("/policies")
def create_policy(policy: PolicyCreate):
    """Save a verified/edited policy and its normalized rules to Supabase."""
    db = _get_db()
    try:
        saved = db.create_policy(policy.model_dump())
        return saved
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.put("/policies/{policy_id}")
def update_policy(policy_id: str, policy: PolicyCreate):
    """Update an existing policy and sync its rules in Supabase."""
    db = _get_db()
    try:
        updated = db.update_policy(policy_id, policy.model_dump())
        return updated
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/policies")
def list_policies():
    db = _get_db()
    return {"policies": db.list_policies()}


@router.get("/policies/{policy_id}")
def get_policy(policy_id: str):
    db = _get_db()
    policy = db.get_policy(policy_id)
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found.")
    rules = db.get_policy_rules(policy_id)
    return {"policy": policy, "rules": rules}


@router.get("/treatments")
def list_treatments():
    """Return available treatments for hospitalization cost estimation."""
    db = _get_db()
    return {"treatments": get_treatments_with_costs(db)}


@router.get("/treatments/{treatment_id}/costs")
def get_treatment_costs(treatment_id: str):
    """Return Low, Average, High illustrative Indian healthcare cost estimates."""
    db = _get_db()
    result = get_cost_estimates_for_treatment(db, treatment_id)
    if not result:
        raise HTTPException(status_code=404, detail="Treatment not found.")
    return result


@router.post("/verify", response_model=VerificationResponse)
def verify_and_calculate(req: VerificationRequest):
    """Run rule verification, step-by-step calculation, and Python Z3 formal verification."""
    rule_results = verify_policy_rules(req.policy, req.expenses)
    calc = calculate_insurance_claim(req.policy, req.expenses)
    z3_res = verify_with_z3(req.policy, calc)

    simulation_id = None
    if req.save_simulation:
        db = _get_db()
        if db.is_connected:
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
                    }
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
    )


@router.post("/simulate", response_model=ScenarioSimulationResponse)
def simulate_scenarios(req: ScenarioSimulationRequest):
    """Simulate Low, Average, and High hospitalization cost scenarios."""
    db = _get_db()
    try:
        return run_scenario_simulation(db, req)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/simulations")
def list_simulations():
    db = _get_db()
    return {"simulations": db.list_simulations()}


@router.post("/reports/pdf")
def download_pdf_report(payload: ReportRequest):
    """Generate and return a downloadable PDF verification & simulation report."""
    pdf_bytes = generate_pdf_report(payload)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="insurance-verification-report.pdf"'},
    )
