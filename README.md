# Automated Health Insurance Policy Verification and Hospitalization Risk Simulation Using Rule-Based Logic

An educational decision-support web application that extracts coverage conditions from health insurance policy PDFs, verifies hospitalization expenses against policy rules, estimates insurer payable vs. patient out-of-pocket costs, formally verifies financial invariants using the **Python Z3 SMT Solver**, simulates Low/Average/High cost scenarios, and generates downloadable PDF reports.

> **Educational Disclaimer:** This project is an educational decision-support system for B.Tech CSE demonstration. Calculations, rule checks, and illustrative Indian healthcare cost estimates do **not** represent official insurer approval or guarantee actual claim settlement.

---

## Technology Stack

- **Frontend:** React.js, Vite, JavaScript, Tailwind CSS, PDF.js (`pdfjs-dist`), Recharts
- **Backend:** Python, FastAPI, Pydantic, `z3-solver`, `pypdf`, ReportLab
- **Database:** Supabase PostgreSQL (`public` schema with Row Level Security)
- **Deployment:** Render (Static Site for Frontend + Web Service for Backend)

---

## Project Structure

```text
health-insurance-verification/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app & CORS setup
│   │   ├── config.py            # Environment configuration
│   │   ├── models.py            # Pydantic request/response schemas
│   │   ├── database.py          # Supabase client & repository
│   │   ├── pdf_processor.py     # pypdf fallback extractor
│   │   ├── policy_extractor.py  # Regex/rule-based policy parser
│   │   ├── rule_engine.py       # Policy verification rules
│   │   ├── cost_estimator.py    # Illustrative Indian healthcare costs
│   │   ├── calculator.py        # Step-by-step claim calculation
│   │   ├── z3_verifier.py       # Python Z3 SMT formal verification
│   │   ├── simulator.py         # Low/Average/High scenario simulation
│   │   ├── report_generator.py  # ReportLab PDF report builder
│   │   └── routes.py            # REST API endpoints
│   ├── tests/
│   │   └── test_engine.py       # Unit & integration tests
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/          # Dashboard, Upload, Policy, Cost, Expenses, Verify, Simulate, Reports
│   │   ├── services/
│   │   │   ├── api.js           # Backend API client
│   │   │   └── pdfExtractor.js  # In-browser PDF.js text extractor
│   │   ├── App.jsx
│   │   └── main.jsx
│   └── package.json
├── supabase/
│   └── schema.sql               # Reference PostgreSQL schema
├── render.yaml                  # Render Blueprint (Web Service + Static Site)
├── .env.example
└── .gitignore
```

---

## Order of Policy Rule Application (No Double-Counting)

1. **Total Hospitalization Expense**: Sum of all 8 categories.
2. **Exclusions & Waiting Period Gate**: If treatment matches an exclusion or tenure is below initial/PED waiting period, 100% is non-eligible.
3. **Room Rent Cap**: Deducts excess daily room charges above the policy limit.
4. **ICU Cap**: Deducts excess daily ICU charges above the policy limit.
5. **Sub-limit Cap**: Applied on the remaining amount *after* room/ICU deductions so deductions are never double-counted.
6. **Policy Deductible**: Subtracted from eligible expense.
7. **Co-payment**: Applied as a percentage on the post-deductible admissible amount.
8. **Sum Insured Ceiling**: Caps insurer payout at `sum_insured`; any excess becomes patient out-of-pocket.

---

## Z3 Formal Verification

The backend executes `z3.Solver()` with `assert_and_track` over 10 formal constraints, including:
- `eligible_expense + non_eligible_expense == total_expense`
- `insurer_payable <= sum_insured`
- `insurer_payable <= eligible_expense`
- `patient_oop >= 0`
- `insurer_payable + patient_oop == total_expense`
- `non_eligible_expense + deductible + copayment + sum_insured_excess == patient_oop`

If any invariant fails, Z3 returns `UNSAT` and extracts `unsat_core()` to pinpoint the conflicting constraints.

---

## Local Setup

### 1. Backend
```bash
cd backend
py -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
# Copy ../.env.example to .env and fill in Supabase keys
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend
```bash
cd frontend
npm install
# Create .env with VITE_API_BASE_URL=http://localhost:8000
npm run dev
```

### 3. Run Tests
```bash
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Render Deployment

1. **Backend Web Service** (`rootDir: backend`):
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Env Vars:** `SUPABASE_URL`, `SUPABASE_KEY`, `ALLOWED_ORIGINS` (set to your Render frontend URL)
2. **Frontend Static Site** (`rootDir: frontend`):
   - **Build Command:** `npm install && npm run build`
   - **Publish Directory:** `dist`
   - **Env Vars:** `VITE_API_BASE_URL` (set to your Render backend URL), `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`
