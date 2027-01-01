-- Local reference copy of public table structure, including changes recorded through migration 006.
-- Documentation only. This file has not been applied to the live database.

CREATE TABLE IF NOT EXISTS public.user_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    is_active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    password_hash TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_user_profiles_email_lower ON public.user_profiles (lower(email));

CREATE TABLE IF NOT EXISTS public.insurance_policies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES public.user_profiles(id) ON DELETE CASCADE,
    policyholder_name TEXT,
    policy_name TEXT NOT NULL,
    insurer_name TEXT NOT NULL,
    policy_number TEXT,
    sum_insured NUMERIC(12, 2) NOT NULL CHECK (sum_insured >= 0),
    room_rent_limit_per_day NUMERIC(10, 2) CHECK (room_rent_limit_per_day IS NULL OR room_rent_limit_per_day >= 0),
    room_rent_limit_percent NUMERIC(5, 2) CHECK (room_rent_limit_percent IS NULL OR (room_rent_limit_percent >= 0 AND room_rent_limit_percent <= 100)),
    icu_limit_per_day NUMERIC(10, 2) CHECK (icu_limit_per_day IS NULL OR icu_limit_per_day >= 0),
    waiting_period_days INTEGER NOT NULL DEFAULT 30 CHECK (waiting_period_days >= 0),
    ped_waiting_period_months INTEGER NOT NULL DEFAULT 24 CHECK (ped_waiting_period_months >= 0),
    co_payment_percent NUMERIC(5, 2) NOT NULL DEFAULT 0 CHECK (co_payment_percent >= 0 AND co_payment_percent <= 100),
    deductible_amount NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (deductible_amount >= 0),
    pre_hospitalization_days INTEGER NOT NULL DEFAULT 30 CHECK (pre_hospitalization_days >= 0),
    post_hospitalization_days INTEGER NOT NULL DEFAULT 60 CHECK (post_hospitalization_days >= 0),
    exclusions JSONB NOT NULL DEFAULT '[]'::jsonb,
    sub_limits JSONB NOT NULL DEFAULT '{}'::jsonb,
    raw_extracted_fields JSONB NOT NULL DEFAULT '{}'::jsonb,
    source_filename TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.policy_rules (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    policy_id UUID REFERENCES public.insurance_policies(id) ON DELETE CASCADE,
    rule_code TEXT NOT NULL,
    rule_category TEXT NOT NULL,
    rule_name TEXT NOT NULL,
    rule_operator TEXT NOT NULL,
    threshold_value NUMERIC(12, 2),
    threshold_unit TEXT,
    rule_params JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_active BOOLEAN NOT NULL DEFAULT true,
    is_global_rule BOOLEAN NOT NULL DEFAULT false,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.treatments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL,
    typical_stay_days INTEGER NOT NULL CHECK (typical_stay_days > 0),
    typical_icu_days INTEGER NOT NULL DEFAULT 0 CHECK (typical_icu_days >= 0),
    is_daycare BOOLEAN NOT NULL DEFAULT false,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.expense_categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    description TEXT,
    display_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.hospital_costs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    treatment_id UUID NOT NULL REFERENCES public.treatments(id) ON DELETE CASCADE,
    category_id UUID NOT NULL REFERENCES public.expense_categories(id) ON DELETE CASCADE,
    low_estimate NUMERIC(12, 2) NOT NULL CHECK (low_estimate >= 0),
    average_estimate NUMERIC(12, 2) NOT NULL CHECK (average_estimate >= low_estimate),
    high_estimate NUMERIC(12, 2) NOT NULL CHECK (high_estimate >= average_estimate),
    currency TEXT NOT NULL DEFAULT 'INR',
    is_illustrative BOOLEAN NOT NULL DEFAULT true,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_hospital_costs_treatment_category UNIQUE (treatment_id, category_id)
);

CREATE TABLE IF NOT EXISTS public.simulations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES public.user_profiles(id) ON DELETE CASCADE,
    policy_id UUID REFERENCES public.insurance_policies(id) ON DELETE SET NULL,
    treatment_id UUID REFERENCES public.treatments(id) ON DELETE SET NULL,
    treatment_name TEXT NOT NULL,
    hospitalization_days INTEGER NOT NULL CHECK (hospitalization_days > 0),
    room_category TEXT NOT NULL,
    input_expenses JSONB NOT NULL,
    total_expense NUMERIC(12, 2) NOT NULL CHECK (total_expense >= 0),
    eligible_expense NUMERIC(12, 2) NOT NULL CHECK (eligible_expense >= 0),
    non_eligible_expense NUMERIC(12, 2) NOT NULL CHECK (non_eligible_expense >= 0),
    estimated_insurer_payable NUMERIC(12, 2) NOT NULL CHECK (estimated_insurer_payable >= 0),
    estimated_patient_oop NUMERIC(12, 2) NOT NULL CHECK (estimated_patient_oop >= 0),
    deductions_breakdown JSONB NOT NULL DEFAULT '[]'::jsonb,
    verification_results JSONB NOT NULL DEFAULT '[]'::jsonb,
    z3_status TEXT NOT NULL CHECK (z3_status IN ('SAT', 'UNSAT', 'UNKNOWN')),
    z3_explanation TEXT NOT NULL,
    scenario_comparison JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_insurance_policies_user_id ON public.insurance_policies (user_id);
CREATE INDEX IF NOT EXISTS idx_policy_rules_policy_id ON public.policy_rules (policy_id);
CREATE INDEX IF NOT EXISTS idx_hospital_costs_category_id ON public.hospital_costs (category_id);
CREATE INDEX IF NOT EXISTS idx_hospital_costs_treatment_id ON public.hospital_costs (treatment_id);
CREATE INDEX IF NOT EXISTS idx_simulations_created_at ON public.simulations (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_simulations_policy_id ON public.simulations (policy_id);
CREATE INDEX IF NOT EXISTS idx_simulations_user_id ON public.simulations (user_id);
