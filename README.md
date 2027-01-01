# Automated Health Insurance Policy Verification and Hospitalization Risk Simulation Using Rule-Based Logic

An educational decision-support web application that extracts coverage conditions from health insurance policy PDFs, verifies hospitalization expenses against policy rules, estimates insurer payable vs. patient out-of-pocket costs, formally verifies financial invariants using the **Python Z3 SMT Solver**, simulates Low/Average/High cost scenarios, and generates downloadable PDF reports — now featuring **Supabase Authentication**, **Role-Based Access Control (User & Administrator)**, and a **6-Section Admin Control Center**.

> **Educational Disclaimer:** This project is an educational decision-support system for B.Tech CSE demonstration. Calculations, rule checks, and illustrative Indian healthcare cost estimates do **not** represent official insurer approval or guarantee actual claim settlement.

---

## Technology Stack

- **Frontend:** React.js, Vite, JavaScript, Tailwind CSS, PDF.js (`pdfjs-dist`), Recharts, `@supabase/supabase-js`
- **Backend:** Python, FastAPI, Pydantic, `z3-solver`, `pypdf`, ReportLab
- **Database & Auth:** Supabase PostgreSQL (`public` schema with Row Level Security) + Supabase Auth (JWT)
- **Deployment:** Render (Static Site for Frontend + Web Service for Backend)

---

## Roles & Modules

### Normal User (9 Navigation Items: 8 Core Modules + Account)
1. **Dashboard** — Summary KPIs, coverage split & scenario comparison charts
2. **Upload Policy** — In-browser PDF.js extraction + backend fallback
3. **Policy Details** — Editable fields, unavailable markers, save to user account
4. **Cost Estimation** — Illustrative Indian healthcare estimates synced with Admin updates
5. **Manual Expenses** — Validated non-negative hospitalization expense form
6. **Policy Verification** — Rule-by-rule checks, step-by-step calculation, Python Z3 Solver (`SAT`/`UNSAT`/`UNKNOWN`)
7. **Scenario Simulation** — Low / Average / High comparison charts & Z3 checks
8. **Reports** — Downloadable ReportLab PDF report
9. **My Account & History** — My Profile, My Uploaded Policies, My Verification History, My Saved Simulations, Logout

### Administrator (6 Main Sections)
1. **Dashboard** — Live user, policy, verification, and simulation counts + recent activity & charts
2. **User Management** — Search users by name/email, activate/deactivate accounts, manage roles
3. **Treatment & Cost Management** — Add/edit/delete treatments, categories, and Low/Average/High cost estimates (immediately reflected in User Cost Estimation & Simulation)
4. **Policy Rules Management** — Manage global baseline rules (Room rent, ICU, Waiting periods, PED, Co-payment, Deductible, Sub-limits, Exclusions) synced with the FastAPI verification engine & Z3 Solver
5. **Verification Monitoring** — Search/filter verification runs, Z3 outcomes, and common ineligible reasons
6. **Reports & Analytics** — Monthly registrations, verifications over time, top treatments, outcomes with date filters

---

## Demonstration Authentication & Administrator Setup

### How Security Works
- **Instant Demo User Registration (`POST /api/auth/register`):** Normal users register with Full Name, Email (e.g., `student01@gmail.com`), and Password. No email confirmation is required. Passwords are hashed with **PBKDF2-HMAC-SHA256** + random salt and stored in `public.user_profiles` with `role = 'user'`. Duplicate emails are rejected (`409 Conflict`).
- **Backend-Issued JWTs (`POST /api/auth/login`):** FastAPI verifies credentials and issues a signed `HS256` JWT (`JWT_SECRET`). Every protected API endpoint verifies the token and loads the authoritative role on the backend—never trusting frontend-supplied roles.
- **Role-Based Access Control:** Normal users cannot access `/api/admin/*` (`403 Forbidden`) and can only read/write their own policies, simulations, and verification records.

### Fixed Demo Administrator Credentials (Configurable via `backend/.env`)
Set these variables in `backend/.env` (sample values are provided in `.env.example`):
```env
JWT_SECRET=replace_with_a_strong_random_secret_key
DEMO_ADMIN_EMAIL=admin@healthverify.demo
DEMO_ADMIN_PASSWORD=Admin@12345
DEMO_ADMIN_NAME=System Administrator
```
Log in with `admin@healthverify.demo` / `Admin@12345` on the Sign In screen to open the **6-Section Administrator Dashboard** directly.

---

## Local Setup

Run these PowerShell commands from the repository root. Python 3.14 and Node 22
were used for the local build checks. Install the dependencies once:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm --prefix frontend ci
```

Copy the backend example and fill in your existing Supabase
project URL and backend key. Keep the resulting file local.

```powershell
Copy-Item backend/.env.example backend/.env
```

Create `frontend/.env.local` with the API address:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Start the backend in terminal 1:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Start the frontend in terminal 2, from the repository root:

```powershell
npm --prefix frontend run dev
```

Open http://localhost:5173 . The API health endpoint is
http://localhost:8000/api/health and API documentation is at
http://localhost:8000/docs . A disconnected Supabase configuration leaves
database-backed features unavailable.

To check the configured database without changing records, run from the root:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe check_database.py
Set-Location ..
```

The health endpoint reports whether a Supabase client was configured.
The separate database check performs a zero-row read to test connectivity.
Set `VITE_API_BASE_URL` in `frontend/.env.local` if using a different API address.
Restart Vite after changing that file.

Alternatively, after installing dependencies and configuring `backend/.env`,
start both local servers from the repository root with:

```powershell
.\start-local.ps1
```

Open http://127.0.0.1:5173 . The launcher waits for the backend health endpoint
and stops its backend process when the frontend exits. Backend logs are in
`.local-run`. If port 8000 or 5173 is occupied, stop the conflicting server
before launching.

### Offline checks

From the repository root:

```powershell
Set-Location backend
$env:SUPABASE_URL = ""
$env:SUPABASE_KEY = ""
..\.venv\Scripts\python.exe -m pytest tests/test_policy_workflow.py -q
Set-Location ..
node --test frontend/tests/formatApiError.test.js
npm --prefix frontend run build
```

### Policy values and simulations

Review extracted clauses before calculating. Unknown numeric terms remain
unavailable until supplied, and room/ICU limits can be explicitly marked
unlimited. The optional illustrative values are fixed demonstration assumptions
without a statistical source. They are labelled Average Estimated and remain
separate from verified policy terms. The calculation uses the active policy;
global baselines require explicit opt-in through the API.

Selecting a cost tier stays on Cost Estimation. Use Transfer to Manual Expenses
to copy the selected breakdown. Editing inputs clears prior results.

The local `supabase/schema.sql` is a reference for the existing live table
structure. It has not been applied to the live project.

The existing database has non-null numeric policy columns. Unknown values are
encoded with an explicit `unknown_fields` list in the existing JSON metadata
and a storage placeholder in those columns. The API restores them as null.
Consumers reading the table directly must consult this metadata. Estimated
values retain their source labels and are excluded from normalized policy rules.

Extraction is pattern-based. Review ambiguous clauses and disease names before
using the result. Disease waiting periods currently match the recorded
condition name exactly, ignoring case and surrounding whitespace.

## Render Deployment

1. **Backend Web Service** (`rootDir: backend`):
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Env Vars:** `SUPABASE_URL`, `SUPABASE_KEY`, `ALLOWED_ORIGINS`
2. **Frontend Static Site** (`rootDir: frontend`):
   - **Build Command:** `npm install && npm run build`
   - **Publish Directory:** `dist`
   - **Env Vars:** `VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`
