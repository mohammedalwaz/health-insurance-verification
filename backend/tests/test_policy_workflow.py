"""Offline business-logic regression tests. No live database calls."""
import pytest
from pypdf import PdfReader
from io import BytesIO

from app.calculator import calculate_insurance_claim
from app.models import ExpenseInput, PolicyCreate, ReportRequest, VerificationResponse
from app.policy_extractor import extract_policy_fields
from app.policy_insights import policy_risk_points
from app.report_generator import generate_pdf_report
from app.rule_engine import verify_policy_rules
from app.z3_verifier import verify_with_z3
from app.models import ScenarioSimulationRequest
from app.simulator import run_scenario_simulation
from app.pdf_processor import extract_text_from_pdf_bytes
from reportlab.pdfgen import canvas


def policy(**overrides):
    data = dict(policy_name="Test plan", insurer_name="Example", sum_insured=500000,
                room_rent_limit_per_day=5000, icu_limit_per_day=10000,
                waiting_period_days=30, ped_waiting_period_months=24,
                co_payment_percent=10, deductible_amount=5000)
    return PolicyCreate(**(data | overrides))


def expenses(**overrides):
    data = dict(treatment_name="Appendectomy", hospitalization_days=3, icu_days=1,
                room_charges=15000, icu_charges=12000, surgery_charges=40000,
                additional_expenses={"ambulance": 3000})
    return ExpenseInput(**(data | overrides))


@pytest.mark.parametrize("amount,expected", [
    ("Rs. 5,00,000", 500000), ("INR 5 Lakhs", 500000),
    ("Rupees 2 Crores", 20000000), ("\u20b910,00,000", 1000000),
])
def test_currency(amount, expected):
    extracted, *_ = extract_policy_fields("Sum Insured: " + amount)
    assert extracted["sum_insured"] == expected


def test_extraction_context():
    extracted, *_ = extract_policy_fields(
        "PED Waiting Period: 36 days\nInitial Waiting Period: 30 days\n"
        "Room Rent Limit: INR 1% of Sum Insured\nCosmetic surgery is covered."
    )
    assert extracted["waiting_period_days"] == 30
    assert extracted["room_rent_limit_per_day"] is None
    assert extracted["room_rent_limit_percent"] == 1
    assert not extracted["exclusions"]
    written, *_ = extract_policy_fields("Sum Insured: Rupees Five Lakhs Only")
    assert written["sum_insured"] == 500000


def test_unknown_values_block_calculation():
    with pytest.raises(ValueError, match="require review"):
        calculate_insurance_claim(policy(deductible_amount=None), expenses())
    with pytest.raises(ValueError, match="require review"):
        calculate_insurance_claim(policy(room_rent_limit_per_day=None), expenses())
    p = policy(room_rent_limit_per_day=None, field_sources={
        "room_rent_limit_per_day": {"status": "Manually Entered", "value_mode": "unlimited"}})
    assert calculate_insurance_claim(p, expenses()).total_expense == 70000


def test_calculation_and_z3():
    p, e = policy(), expenses()
    c = calculate_insurance_claim(p, e)
    assert c.total_expense == 70000
    assert c.room_rent_deduction == 5000
    assert c.icu_deduction == 2000
    assert c.deductible_applied == 5000
    assert c.copayment_applied == 5800
    assert c.estimated_insurer_payable + c.estimated_patient_oop == c.total_expense
    assert verify_with_z3(p, c).status == "SAT"


def test_days_and_exclusions():
    with pytest.raises(ValueError, match="ICU days"):
        expenses(icu_days=4)
    p = policy(exclusions=["Cosmetic Surgery"])
    c = calculate_insurance_claim(p, expenses(treatment_name="Heart Surgery"))
    assert c.exclusion_deduction == 0


def test_sublimit_and_report():
    p = policy(sub_limits={"Appendectomy": 20000})
    e = expenses()
    c = calculate_insurance_claim(p, e)
    assert c.sub_limit_deduction > 0
    assert policy_risk_points(p)
    v = VerificationResponse(calculation=c, rule_results=verify_policy_rules(p, e),
                             z3_verification=verify_with_z3(p, c), disclaimer="Educational")
    pdf = generate_pdf_report(ReportRequest(policy=p, expenses=e, verification=v))
    assert len(PdfReader(BytesIO(pdf)).pages) >= 1


def test_pdf_text_and_disease_wait():
    buffer = BytesIO()
    document = canvas.Canvas(buffer)
    document.drawString(50, 700, "Cataract Waiting Period: 2 years")
    document.showPage()
    document.save()
    text, pages, scanned = extract_text_from_pdf_bytes(buffer.getvalue())
    extracted, *_ = extract_policy_fields(text)
    assert pages == 1 and not scanned
    assert extracted["disease_waiting_periods"] == {"Cataract": 24}
    p = policy(disease_waiting_periods={"Cataract": 24})
    c = calculate_insurance_claim(p, expenses(treatment_name="Cataract", policy_tenure_days=400))
    assert c.estimated_insurer_payable == 0


def test_scenarios_include_new_categories():
    class FakeCosts:
        def get_treatment_by_id(self, _):
            return {"name": "Appendectomy", "typical_stay_days": 3, "typical_icu_days": 1}

        def get_treatment_costs(self, _):
            return [{"expense_categories": {"code": code}, "low_estimate": amount,
                     "average_estimate": amount * 2, "high_estimate": amount * 3}
                    for code, amount in [("surgery", 1000), ("ambulance", 500)]]

    result = run_scenario_simulation(FakeCosts(), ScenarioSimulationRequest(policy=policy(), treatment_id="test"))
    assert [s.total_expense for s in result.scenarios] == [1500, 3000, 4500]
    assert all(s.calculation and s.z3_status == "SAT" for s in result.scenarios)


def test_unknown_storage_round_trip():
    from app.routes import policy_storage_payload, restore_policy_metadata
    p = policy(deductible_amount=None, co_payment_percent=0)
    stored = policy_storage_payload(p)
    assert stored["deductible_amount"] == 0
    restored = restore_policy_metadata(stored)
    assert restored["deductible_amount"] is None
    assert restored["co_payment_percent"] == 0
