"""Pydantic request and response models for the Health Insurance Verification API."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, model_validator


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
    waiting_period_days: Optional[int] = Field(default=None, ge=0)
    ped_waiting_period_months: Optional[int] = Field(default=None, ge=0)
    co_payment_percent: Optional[float] = Field(default=None, ge=0, le=100)
    deductible_amount: Optional[float] = Field(default=None, ge=0)
    pre_hospitalization_days: Optional[int] = Field(default=None, ge=0)
    post_hospitalization_days: Optional[int] = Field(default=None, ge=0)
    exclusions: List[str] = Field(default_factory=list)
    sub_limits: Dict[str, float] = Field(default_factory=dict)
    raw_extracted_fields: Dict[str, Any] = Field(default_factory=dict)
    source_filename: Optional[str] = None
    field_sources: Dict[str, Any] = Field(default_factory=dict)
    conditions: List[Dict[str, Any]] = Field(default_factory=list)
    disease_waiting_periods: Dict[str, int] = Field(default_factory=dict)

    def require_calculable(self, expenses):
        missing = [name for name in ("waiting_period_days", "co_payment_percent", "deductible_amount")
                   if getattr(self, name) is None]
        if expenses.is_pre_existing_condition and self.ped_waiting_period_months is None:
            missing.append("ped_waiting_period_months")
        for charge, field, has_limit in (
            (expenses.room_charges, "room_rent_limit_per_day",
             self.room_rent_limit_per_day is not None or self.room_rent_limit_percent is not None),
            (expenses.icu_charges, "icu_limit_per_day", self.icu_limit_per_day is not None),
        ):
            if charge > 0 and not has_limit and self.field_sources.get(field, {}).get("value_mode") != "unlimited":
                missing.append(field)
        if missing:
            raise ValueError("Policy values require review before calculation: " + ", ".join(missing))


class PolicyTextExtractRequest(BaseModel):
    """Request payload when frontend extracts PDF text via PDF.js."""

    raw_text: str = Field(..., min_length=10)
    filename: Optional[str] = None


class PolicyExtractionResponse(BaseModel):
    """Structured extraction result with confidence/availability markers and source evidence."""

    extracted: Dict[str, Any]
    unavailable_fields: List[str]
    confidence_notes: Dict[str, str]
    field_sources: Dict[str, Any] = Field(default_factory=dict)
    conflicts: Dict[str, str] = Field(default_factory=dict)
    text_length: int
    num_pages: int = 1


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
    additional_expenses: Dict[str, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_expenses(self):
        if self.icu_days > self.hospitalization_days:
            raise ValueError("ICU days cannot exceed hospitalization days.")
        if any(value < 0 for value in self.additional_expenses.values()):
            raise ValueError("Additional expenses cannot be negative.")
        return self


class VerificationRequest(BaseModel):
    """Combined request for rule verification, calculation, and Z3 check."""

    policy: PolicyCreate
    policy_id: Optional[str] = None
    expenses: ExpenseInput
    save_simulation: bool = True
    use_illustrative_baselines: bool = False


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
    source_status: str = "Calculated"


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
    risk_points: List[Dict[str, Any]] = Field(default_factory=list)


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
    calculation: Optional[CalculationBreakdown] = None


class ScenarioSimulationRequest(BaseModel):
    """Request to simulate Low, Average, and High hospitalization scenarios."""

    policy: PolicyCreate
    treatment_id: str
    room_category: Literal["General Ward", "Twin Sharing", "Single Private", "Deluxe / Suite", "ICU"] = "Single Private"
    policy_tenure_days: int = Field(default=365, ge=0)
    is_pre_existing_condition: bool = False
    use_illustrative_baselines: bool = False


class ScenarioSimulationResponse(BaseModel):
    """Comparison of Low, Average, and High scenarios."""

    treatment_name: str
    is_illustrative: bool = True
    disclaimer: str
    scenarios: List[ScenarioItem]
    risk_points: List[Dict[str, Any]] = Field(default_factory=list)


class ReportRequest(BaseModel):
    """Payload to generate a downloadable PDF verification report."""

    policy: PolicyCreate
    expenses: ExpenseInput
    verification: VerificationResponse
    scenarios: Optional[List[ScenarioItem]] = None


# ==========================================
# Auth, User Profile & Admin Models
# ==========================================

class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=150)
    password: str = Field(..., min_length=6, max_length=128)
    confirm_password: str = Field(..., min_length=6, max_length=128)

    @model_validator(mode="after")
    def validate_registration(self):
        if "@" not in self.email or "." not in self.email.split("@")[-1]:
            raise ValueError("Please enter a valid email address.")
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)


class AdminUserUpdateRequest(BaseModel):
    role: Optional[Literal["user", "admin"]] = None
    is_active: Optional[bool] = None


class AdminTreatmentRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(..., min_length=2, max_length=80)
    typical_stay_days: int = Field(..., ge=1, le=365)
    typical_icu_days: int = Field(default=0, ge=0, le=365)
    is_daycare: bool = False
    description: Optional[str] = None

    @model_validator(mode="after")
    def check_icu_days(self):
        if self.typical_icu_days > self.typical_stay_days:
            raise ValueError("typical_icu_days cannot exceed typical_stay_days.")
        return self


class AdminCostUpsertRequest(BaseModel):
    treatment_id: str
    category_id: str
    low_estimate: float = Field(..., ge=0)
    average_estimate: float = Field(..., ge=0)
    high_estimate: float = Field(..., ge=0)
    notes: Optional[str] = None

    @model_validator(mode="after")
    def check_cost_order(self):
        if self.average_estimate < self.low_estimate:
            raise ValueError("average_estimate must be >= low_estimate.")
        if self.high_estimate < self.average_estimate:
            raise ValueError("high_estimate must be >= average_estimate.")
        return self


class AdminExpenseCategoryRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=60, pattern=r"^[a-z0-9_]+$")
    name: str = Field(..., min_length=2, max_length=100)
    description: Optional[str] = None
    display_order: int = Field(default=10, ge=0)


class AdminPolicyRuleRequest(BaseModel):
    rule_code: str = Field(..., min_length=2, max_length=60)
    rule_category: Literal[
        "room_rent",
        "icu_limit",
        "waiting_period",
        "co_payment",
        "deductible",
        "coverage",
        "sub_limit",
        "exclusion",
    ]
    rule_name: str = Field(..., min_length=2, max_length=120)
    rule_operator: Literal["lte", "gte", "eq", "percent", "subtract", "not_in"]
    threshold_value: Optional[float] = Field(default=None, ge=0)
    threshold_unit: Optional[str] = None
    rule_params: Dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True
    description: Optional[str] = None

    @model_validator(mode="after")
    def validate_rule_bounds(self):
        if self.rule_category == "co_payment" and self.threshold_value is not None:
            if self.threshold_value > 100:
                raise ValueError("Co-payment percentage cannot exceed 100%.")
        if self.rule_category in ("room_rent", "icu_limit", "deductible") and self.threshold_value is None:
            raise ValueError(f"{self.rule_category} rule requires a non-negative threshold_value.")
        return self
