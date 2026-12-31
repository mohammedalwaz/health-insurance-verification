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

## Authentication & First Administrator Setup

### How Security Works
- Public registration (`/register` tab) creates a Supabase Auth user and triggers `public.handle_new_user()` which **always** assigns `role = 'user'`. Public users can never self-register as administrators.
- Every API request sends the Supabase `Bearer <access_token>` JWT. FastAPI verifies the token via `supabase.auth.get_user(token)` and reads the authoritative `role` and `is_active` status from `public.user_profiles` (never trusting frontend-supplied roles).
- A PostgreSQL `BEFORE UPDATE` trigger (`trg_protect_user_profile_role`) blocks non-admin users from modifying their own `role` or `is_active` columns.

### Creating the First Administrator (One-Time Setup)
1. Register a normal account through the application UI (or create a user in **Supabase Dashboard → Authentication → Users**).
2. Open **Supabase Dashboard → SQL Editor** and run:
   ```sql
   UPDATE public.user_profiles
   SET role = 'admin'
   WHERE email = 'your-admin-email@example.com';
   ```
3. Log in with that email and password on the welcome page — the backend will detect `role = 'admin'` and route you to the **Admin Dashboard**.

---

## Local Setup

### 1. Backend
```bash
cd backend
py -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
# Configure backend/.env using ../.env.example
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend
```bash
cd frontend
npm install
# Configure frontend/.env with VITE_API_BASE_URL, VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY
npm run dev
```

### 3. Run Backend Tests
```bash
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Render Deployment

1. **Backend Web Service** (`rootDir: backend`):
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Env Vars:** `SUPABASE_URL`, `SUPABASE_KEY`, `ALLOWED_ORIGINS`
2. **Frontend Static Site** (`rootDir: frontend`):
   - **Build Command:** `npm install && npm run build`
   - **Publish Directory:** `dist`
   - **Env Vars:** `VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`
