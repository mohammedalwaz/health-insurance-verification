"""Pydantic request and response models for the Health Insurance Verification API."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class PolicyCreate(BaseModel):
    """Policy details extracted from PDF or entered/edited manually."""

    policyholder_name: Optional[str] = None
    policy_name: str = Field(..., min_length=1)
    insurer_name: str = Field(..., min_length=1)
    policy_number: Optional[str] = None
    sum_insured: float = Field(..., ge=0)
    room_rent_limit_per_day: Optional[float] = Field(default=None, ge=0)
    room_rent_limit_percent: Optional[float] = Field(default=None, ge=0, le=100)
    icu_limit_per_day: Optional[float] = Field(default=None, ge=0)
    waiting_period_days: int = Field(default=30, ge=0)
    ped_waiting_period_months: int = Field(default=24, ge=0)
    co_payment_percent: float = Field(default=0.0, ge=0, le=100)
    deductible_amount: float = Field(default=0.0, ge=0)
    pre_hospitalization_days: int = Field(default=30, ge=0)
    post_hospitalization_days: int = Field(default=60, ge=0)
    exclusions: List[str] = Field(default_factory=list)
    sub_limits: Dict[str, float] = Field(default_factory=dict)
    raw_extracted_fields: Dict[str, Any] = Field(default_factory=dict)
    source_filename: Optional[str] = None


class PolicyTextExtractRequest(BaseModel):
    """Request payload when frontend extracts PDF text via PDF.js."""

    raw_text: str = Field(..., min_length=10)
    filename: Optional[str] = None


class PolicyExtractionResponse(BaseModel):
    """Structured extraction result with confidence/availability markers."""

    extracted: Dict[str, Any]
    unavailable_fields: List[str]
    confidence_notes: Dict[str, str]
    text_length: int


class ExpenseInput(BaseModel):
    """Manual or estimated hospitalization expense breakdown."""

    treatment_name: str = Field(..., min_length=1)
    treatment_id: Optional[str] = None
    hospitalization_days: int = Field(..., ge=1, le=365)
    icu_days: int = Field(default=0, ge=0, le=365)
    room_category: Literal["General Ward", "Twin Sharing", "Single Private", "Deluxe / Suite", "ICU"] = "Single Private"
    policy_tenure_days: int = Field(default=365, ge=0)
    is_pre_existing_condition: bool = False
    room_charges: float = Field(default=0.0, ge=0)
    icu_charges: float = Field(default=0.0, ge=0)
    surgery_charges: float = Field(default=0.0, ge=0)
    medicines: float = Field(default=0.0, ge=0)
    tests: float = Field(default=0.0, ge=0)
    doctor_fees: float = Field(default=0.0, ge=0)
    nursing_charges: float = Field(default=0.0, ge=0)
    other_expenses: float = Field(default=0.0, ge=0)


class VerificationRequest(BaseModel):
    """Combined request for rule verification, calculation, and Z3 check."""

    policy: PolicyCreate
    policy_id: Optional[str] = None
    expenses: ExpenseInput
    save_simulation: bool = True


class RuleCheckResult(BaseModel):
    """Outcome of a single policy rule check."""

    rule_code: str
    rule_name: str
    category: str
    status: Literal["PASS", "FAIL", "WARNING", "NOT_APPLICABLE"]
    deduction_amount: float = 0.0
    reason: str


class CalculationStep(BaseModel):
    """One transparent step in the insurance calculation pipeline."""

    step_number: int
    title: str
    description: str
    amount_before: float
    deduction: float
    amount_after: float


class CalculationBreakdown(BaseModel):
    """Full transparent insurance calculation result."""

    total_expense: float
    eligible_expense: float
    non_eligible_expense: float
    room_rent_deduction: float
    icu_deduction: float
    sub_limit_deduction: float
    exclusion_deduction: float
    deductible_applied: float
    copayment_applied: float
    sum_insured_excess: float
    total_deductions: float
    estimated_insurer_payable: float
    estimated_patient_oop: float
    steps: List[CalculationStep]


class Z3VerificationResult(BaseModel):
    """Result from the Python Z3 SMT Solver."""

    status: Literal["SAT", "UNSAT", "UNKNOWN"]
    constraints_checked: List[str]
    conflicting_constraints: List[str]
    explanation: str
    solver_model: Optional[Dict[str, str]] = None


class VerificationResponse(BaseModel):
    """Complete verification, calculation, and Z3 response."""

    simulation_id: Optional[str] = None
    rule_results: List[RuleCheckResult]
    calculation: CalculationBreakdown
    z3_verification: Z3VerificationResult
    disclaimer: str


class ScenarioItem(BaseModel):
    """Single scenario (Low / Average / High) result."""

    scenario_name: Literal["Low", "Average", "High"]
    total_expense: float
    eligible_expense: float
    estimated_insurer_payable: float
    estimated_patient_oop: float
    total_deductions: float
    z3_status: Literal["SAT", "UNSAT", "UNKNOWN"]
    expenses_by_category: Dict[str, float]
    rule_results: List[RuleCheckResult]


class ScenarioSimulationRequest(BaseModel):
    """Request to simulate Low, Average, and High hospitalization scenarios."""

    policy: PolicyCreate
    treatment_id: str
    room_category: Literal["General Ward", "Twin Sharing", "Single Private", "Deluxe / Suite", "ICU"] = "Single Private"
    policy_tenure_days: int = Field(default=365, ge=0)
    is_pre_existing_condition: bool = False


class ScenarioSimulationResponse(BaseModel):
    """Comparison of Low, Average, and High scenarios."""

    treatment_name: str
    is_illustrative: bool = True
    disclaimer: str
    scenarios: List[ScenarioItem]


class ReportRequest(BaseModel):
    """Payload to generate a downloadable PDF verification report."""

    policy: PolicyCreate
    expenses: ExpenseInput
    verification: VerificationResponse
    scenarios: Optional[List[ScenarioItem]] = None
