"""Supabase PostgreSQL database client and repository helpers."""

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from supabase import Client, create_client
from .config import get_settings


def get_supabase_client(access_token: Optional[str] = None) -> Optional[Client]:
    """Create a Supabase client, optionally scoped with a user's JWT for RLS."""
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_key:
        return None
    client = create_client(settings.supabase_url, settings.supabase_key)
    if access_token:
        client.postgrest.auth(access_token)
    return client


class DatabaseService:
    """Data access layer for public schema tables in Supabase."""

    def __init__(
        self,
        client: Optional[Client] = None,
        access_token: Optional[str] = None,
    ) -> None:
        self.client = client or get_supabase_client(access_token=access_token)

    @property
    def is_connected(self) -> bool:
        return self.client is not None

    # ------------------------------------------
    # User Profile & Demo Auth Persistence
    # ------------------------------------------
    def get_user_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        if not self.client:
            return None
        res = (
            self.client.table("user_profiles")
            .select("id, full_name, email, role, is_active, created_at, updated_at")
            .eq("id", user_id)
            .limit(1)
            .execute()
        )
        return res.data[0] if res.data else None

    def get_user_for_login(self, email: str) -> Optional[Dict[str, Any]]:
        """Fetch user including password_hash strictly for login verification."""
        if not self.client:
            return None
        res = (
            self.client.table("user_profiles")
            .select("id, full_name, email, role, is_active, password_hash")
            .ilike("email", email.strip().lower())
            .limit(1)
            .execute()
        )
        return res.data[0] if res.data else None

    def create_demo_user(self, full_name: str, email: str, password_hash: str) -> Dict[str, Any]:
        """Insert a new normal user account (always role='user')."""
        if not self.client:
            raise RuntimeError("Supabase client is not configured.")
        res = (
            self.client.table("user_profiles")
            .insert(
                {
                    "full_name": full_name.strip(),
                    "email": email.strip().lower(),
                    "role": "user",
                    "is_active": True,
                    "password_hash": password_hash,
                }
            )
            .execute()
        )
        if not res.data:
            raise RuntimeError("Failed to create user account.")
        row = res.data[0]
        row.pop("password_hash", None)
        return row

    def update_user_profile(self, user_id: str, full_name: str) -> Dict[str, Any]:
        if not self.client:
            raise RuntimeError("Supabase client is not configured.")
        res = (
            self.client.table("user_profiles")
            .update({"full_name": full_name})
            .eq("id", user_id)
            .execute()
        )
        if not res.data:
            raise RuntimeError("Profile update failed.")
        return res.data[0]

    # ------------------------------------------
    # Treatments & Illustrative Costs
    # ------------------------------------------
    def list_treatments(self) -> List[Dict[str, Any]]:
        if not self.client:
            return []
        res = self.client.table("treatments").select("*").order("name").execute()
        return res.data or []

    def list_expense_categories(self) -> List[Dict[str, Any]]:
        if not self.client:
            return []
        res = self.client.table("expense_categories").select("*").order("display_order").execute()
        return res.data or []

    def get_treatment_costs(self, treatment_id: str) -> List[Dict[str, Any]]:
        if not self.client:
            return []
        res = (
            self.client.table("hospital_costs")
            .select("*, expense_categories(code, name, description, display_order)")
            .eq("treatment_id", treatment_id)
            .execute()
        )
        return res.data or []

    def get_treatment_by_id(self, treatment_id: str) -> Optional[Dict[str, Any]]:
        if not self.client:
            return None
        res = self.client.table("treatments").select("*").eq("id", treatment_id).limit(1).execute()
        return res.data[0] if res.data else None

    # ------------------------------------------
    # Policies & Rules (User-scoped + Global)
    # ------------------------------------------
    def create_policy(self, policy_data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
        if not self.client:
            raise RuntimeError("Supabase client is not configured.")
        payload = {**policy_data}
        if user_id:
            payload["user_id"] = user_id
        res = self.client.table("insurance_policies").insert(payload).execute()
        if not res.data:
            raise RuntimeError("Failed to insert policy into Supabase.")
        created = res.data[0]
        self._sync_policy_rules(created["id"], created)
        return created

    def update_policy(self, policy_id: str, policy_data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
        if not self.client:
            raise RuntimeError("Supabase client is not configured.")
        query = self.client.table("insurance_policies").update(policy_data).eq("id", policy_id)
        if user_id:
            query = query.eq("user_id", user_id)
        res = query.execute()
        if not res.data:
            raise RuntimeError(f"Policy {policy_id} not found or access denied.")
        updated = res.data[0]
        self._sync_policy_rules(policy_id, updated)
        return updated

    def list_policies(self, user_id: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        if not self.client:
            return []
        query = self.client.table("insurance_policies").select("*")
        if user_id:
            query = query.eq("user_id", user_id)
        res = query.order("created_at", desc=True).limit(limit).execute()
        return res.data or []

    def get_policy(self, policy_id: str) -> Optional[Dict[str, Any]]:
        if not self.client:
            return None
        res = self.client.table("insurance_policies").select("*").eq("id", policy_id).limit(1).execute()
        return res.data[0] if res.data else None

    def get_policy_rules(self, policy_id: str) -> List[Dict[str, Any]]:
        if not self.client:
            return []
        res = self.client.table("policy_rules").select("*").eq("policy_id", policy_id).execute()
        return res.data or []

    def list_global_rules(self, active_only: bool = False) -> List[Dict[str, Any]]:
        if not self.client:
            return []
        query = self.client.table("policy_rules").select("*").eq("is_global_rule", True)
        if active_only:
            query = query.eq("is_active", True)
        res = query.order("rule_code").execute()
        return res.data or []

    def _sync_policy_rules(self, policy_id: str, policy: Dict[str, Any]) -> None:
        """Persist normalized policy_rules rows separated from calculation logic."""
        if not self.client:
            return
        self.client.table("policy_rules").delete().eq("policy_id", policy_id).execute()
        rules: List[Dict[str, Any]] = [
            {
                "policy_id": policy_id,
                "is_global_rule": False,
                "rule_code": "SUM_INSURED_CAP",
                "rule_category": "coverage",
                "rule_name": "Sum Insured Maximum Limit",
                "rule_operator": "lte",
                "threshold_value": float(policy.get("sum_insured") or 0),
                "threshold_unit": "INR",
                "description": "Total insurer payout cannot exceed Sum Insured.",
            },
            {
                "policy_id": policy_id,
                "is_global_rule": False,
                "rule_code": "INITIAL_WAITING_PERIOD",
                "rule_category": "waiting_period",
                "rule_name": "Initial Waiting Period",
                "rule_operator": "gte",
                "threshold_value": float(policy.get("waiting_period_days") or 0),
                "threshold_unit": "days",
                "description": "Non-accidental hospitalizations require policy tenure >= initial waiting period.",
            },
            {
                "policy_id": policy_id,
                "is_global_rule": False,
                "rule_code": "PED_WAITING_PERIOD",
                "rule_category": "waiting_period",
                "rule_name": "Pre-Existing Disease Waiting Period",
                "rule_operator": "gte",
                "threshold_value": float(policy.get("ped_waiting_period_months") or 0),
                "threshold_unit": "months",
                "description": "Pre-existing diseases are covered only after PED waiting period.",
            },
            {
                "policy_id": policy_id,
                "is_global_rule": False,
                "rule_code": "CO_PAYMENT",
                "rule_category": "co_payment",
                "rule_name": "Co-payment Percentage",
                "rule_operator": "percent",
                "threshold_value": float(policy.get("co_payment_percent") or 0),
                "threshold_unit": "percent",
                "description": "Percentage of admissible claim borne by the policyholder.",
            },
            {
                "policy_id": policy_id,
                "is_global_rule": False,
                "rule_code": "DEDUCTIBLE",
                "rule_category": "deductible",
                "rule_name": "Policy Deductible",
                "rule_operator": "subtract",
                "threshold_value": float(policy.get("deductible_amount") or 0),
                "threshold_unit": "INR",
                "description": "Fixed amount borne by policyholder before insurer pays.",
            },
        ]
        if policy.get("room_rent_limit_per_day") is not None:
            rules.append(
                {
                    "policy_id": policy_id,
                    "is_global_rule": False,
                    "rule_code": "ROOM_RENT_DAILY_CAP",
                    "rule_category": "room_rent",
                    "rule_name": "Daily Room Rent Limit",
                    "rule_operator": "lte",
                    "threshold_value": float(policy["room_rent_limit_per_day"]),
                    "threshold_unit": "INR",
                    "description": "Maximum eligible room rent per day.",
                }
            )
        if policy.get("icu_limit_per_day") is not None:
            rules.append(
                {
                    "policy_id": policy_id,
                    "is_global_rule": False,
                    "rule_code": "ICU_DAILY_CAP",
                    "rule_category": "icu_limit",
                    "rule_name": "Daily ICU Limit",
                    "rule_operator": "lte",
                    "threshold_value": float(policy["icu_limit_per_day"]),
                    "threshold_unit": "INR",
                    "description": "Maximum eligible ICU charges per day.",
                }
            )
        metadata = (policy.get("raw_extracted_fields") or {}).get("_healthguard") or {}
        sources = metadata.get("field_sources", {})
        unknown = set(metadata.get("unknown_fields", []))
        fields = {
            "SUM_INSURED_CAP": "sum_insured", "INITIAL_WAITING_PERIOD": "waiting_period_days",
            "PED_WAITING_PERIOD": "ped_waiting_period_months", "CO_PAYMENT": "co_payment_percent",
            "DEDUCTIBLE": "deductible_amount", "ROOM_RENT_DAILY_CAP": "room_rent_limit_per_day",
            "ICU_DAILY_CAP": "icu_limit_per_day",
        }
        rules = [r for r in rules if fields[r["rule_code"]] not in unknown
                 and policy.get(fields[r["rule_code"]]) is not None
                 and sources.get(fields[r["rule_code"]], {}).get("status") != "Average Estimated"]
        if rules:
            self.client.table("policy_rules").insert(rules).execute()

    # ------------------------------------------
    # Simulations / Verifications
    # ------------------------------------------
    def save_simulation(self, sim_data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
        if not self.client:
            raise RuntimeError("Supabase client is not configured.")
        payload = {**sim_data}
        if user_id:
            payload["user_id"] = user_id
        res = self.client.table("simulations").insert(payload).execute()
        if not res.data:
            raise RuntimeError("Failed to save simulation.")
        return res.data[0]

    def list_simulations(self, user_id: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        if not self.client:
            return []
        query = self.client.table("simulations").select("*")
        if user_id:
            query = query.eq("user_id", user_id)
        res = query.order("created_at", desc=True).limit(limit).execute()
        return res.data or []

    # ------------------------------------------
    # Administrator Operations
    # ------------------------------------------
    def admin_list_users(self, search: Optional[str] = None) -> List[Dict[str, Any]]:
        if not self.client:
            return []
        res = (
            self.client.table("user_profiles")
            .select("id, full_name, email, role, is_active, created_at, updated_at")
            .order("created_at", desc=True)
            .execute()
        )
        users = res.data or []
        if search:
            q = search.strip().lower()
            users = [
                u for u in users
                if q in (u.get("full_name") or "").lower() or q in (u.get("email") or "").lower()
            ]
        return users

    def admin_update_user(self, target_user_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        if not self.client:
            raise RuntimeError("Supabase client is not configured.")
        clean = {k: v for k, v in updates.items() if v is not None}
        if not clean:
            raise ValueError("No valid fields provided for update.")
        res = (
            self.client.table("user_profiles")
            .update(clean)
            .eq("id", target_user_id)
            .execute()
        )
        if not res.data:
            raise RuntimeError("User not found or update failed.")
        return res.data[0]

    def admin_create_treatment(self, data: Dict[str, Any]) -> Dict[str, Any]:
        res = self.client.table("treatments").insert(data).execute()
        if not res.data:
            raise RuntimeError("Failed to create treatment.")
        return res.data[0]

    def admin_update_treatment(self, treatment_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        res = self.client.table("treatments").update(data).eq("id", treatment_id).execute()
        if not res.data:
            raise RuntimeError("Treatment not found.")
        return res.data[0]

    def admin_delete_treatment(self, treatment_id: str) -> None:
        self.client.table("treatments").delete().eq("id", treatment_id).execute()

    def admin_upsert_hospital_cost(self, data: Dict[str, Any]) -> Dict[str, Any]:
        payload = {**data, "currency": "INR", "is_illustrative": True}
        res = (
            self.client.table("hospital_costs")
            .upsert(payload, on_conflict="treatment_id,category_id")
            .execute()
        )
        if not res.data:
            raise RuntimeError("Failed to upsert hospital cost.")
        return res.data[0]

    def admin_create_expense_category(self, data: Dict[str, Any]) -> Dict[str, Any]:
        res = self.client.table("expense_categories").insert(data).execute()
        if not res.data:
            raise RuntimeError("Failed to create expense category.")
        return res.data[0]

    def admin_create_global_rule(self, data: Dict[str, Any]) -> Dict[str, Any]:
        payload = {**data, "policy_id": None, "is_global_rule": True}
        res = self.client.table("policy_rules").insert(payload).execute()
        if not res.data:
            raise RuntimeError("Failed to create global policy rule.")
        return res.data[0]

    def admin_update_global_rule(self, rule_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        payload = {**data, "updated_at": datetime.now(timezone.utc).isoformat()}
        res = (
            self.client.table("policy_rules")
            .update(payload)
            .eq("id", rule_id)
            .eq("is_global_rule", True)
            .execute()
        )
        if not res.data:
            raise RuntimeError("Global policy rule not found.")
        return res.data[0]

    def admin_delete_global_rule(self, rule_id: str) -> None:
        self.client.table("policy_rules").delete().eq("id", rule_id).eq("is_global_rule", True).execute()

    def admin_get_dashboard_stats(self) -> Dict[str, Any]:
        users = self.client.table("user_profiles").select("id, full_name, email, role, created_at").execute().data or []
        policies = self.client.table("insurance_policies").select("id, policy_name, insurer_name, user_id, created_at").execute().data or []
        sims = self.client.table("simulations").select(
            "id, user_id, treatment_name, total_expense, eligible_expense, non_eligible_expense, "
            "estimated_insurer_payable, estimated_patient_oop, z3_status, created_at"
        ).order("created_at", desc=True).execute().data or []

        user_map = {u["id"]: u for u in users}
        z3_counts = Counter(s.get("z3_status", "UNKNOWN") for s in sims)
        treatment_counts = Counter(s.get("treatment_name", "Unknown") for s in sims)

        recent_activity = []
        for s in sims[:10]:
            u = user_map.get(s.get("user_id"), {})
            recent_activity.append(
                {
                    "id": s["id"],
                    "user_name": u.get("full_name", "Unknown User"),
                    "user_email": u.get("email", "—"),
                    "treatment_name": s["treatment_name"],
                    "total_expense": float(s["total_expense"]),
                    "estimated_insurer_payable": float(s["estimated_insurer_payable"]),
                    "z3_status": s["z3_status"],
                    "created_at": s["created_at"],
                }
            )

        return {
            "total_users": len(users),
            "total_policies": len(policies),
            "total_verifications": len(sims),
            "total_simulations": len(sims),
            "z3_summary": dict(z3_counts),
            "top_treatments": [{"name": k, "count": v} for k, v in treatment_counts.most_common(6)],
            "recent_activity": recent_activity,
        }

    def admin_list_verifications(
        self, search: Optional[str] = None, z3_status: Optional[str] = None
    ) -> Dict[str, Any]:
        users = self.client.table("user_profiles").select("id, full_name, email").execute().data or []
        user_map = {u["id"]: u for u in users}
        query = self.client.table("simulations").select("*").order("created_at", desc=True).limit(100)
        if z3_status and z3_status != "ALL":
            query = query.eq("z3_status", z3_status)
        sims = query.execute().data or []

        ineligible_reasons: Counter = Counter()
        items = []
        for s in sims:
            u = user_map.get(s.get("user_id"), {})
            u_name = u.get("full_name", "Unknown User")
            u_email = u.get("email", "—")
            if search:
                q = search.strip().lower()
                if (
                    q not in u_name.lower()
                    and q not in u_email.lower()
                    and q not in (s.get("treatment_name") or "").lower()
                ):
                    continue

            failed_rules = [
                r for r in (s.get("verification_results") or [])
                if r.get("status") == "FAIL"
            ]
            for fr in failed_rules:
                ineligible_reasons[fr.get("rule_name", "Rule Failure")] += 1

            items.append(
                {
                    "id": s["id"],
                    "user_id": s.get("user_id"),
                    "user_name": u_name,
                    "user_email": u_email,
                    "treatment_name": s["treatment_name"],
                    "room_category": s["room_category"],
                    "total_expense": float(s["total_expense"]),
                    "eligible_expense": float(s["eligible_expense"]),
                    "non_eligible_expense": float(s["non_eligible_expense"]),
                    "estimated_insurer_payable": float(s["estimated_insurer_payable"]),
                    "estimated_patient_oop": float(s["estimated_patient_oop"]),
                    "z3_status": s["z3_status"],
                    "failed_rules": [fr.get("rule_name") for fr in failed_rules],
                    "created_at": s["created_at"],
                }
            )

        return {
            "verifications": items,
            "common_ineligible_reasons": [
                {"reason": k, "count": v} for k, v in ineligible_reasons.most_common(6)
            ],
        }

    def admin_list_all_policies(self) -> List[Dict[str, Any]]:
        users = self.client.table("user_profiles").select("id, full_name, email").execute().data or []
        user_map = {u["id"]: u for u in users}
        policies = (
            self.client.table("insurance_policies")
            .select("id, user_id, policy_name, insurer_name, sum_insured, co_payment_percent, deductible_amount, source_filename, created_at")
            .order("created_at", desc=True)
            .limit(100)
            .execute()
            .data
            or []
        )
        for p in policies:
            u = user_map.get(p.get("user_id"), {})
            p["user_name"] = u.get("full_name", "Unknown User")
            p["user_email"] = u.get("email", "—")
        return policies

    def admin_get_analytics(self, days: int = 90) -> Dict[str, Any]:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        users = self.client.table("user_profiles").select("id, created_at").gte("created_at", cutoff).execute().data or []
        policies = self.client.table("insurance_policies").select("id, created_at").gte("created_at", cutoff).execute().data or []
        sims = self.client.table("simulations").select(
            "id, treatment_name, total_expense, eligible_expense, non_eligible_expense, estimated_insurer_payable, z3_status, created_at"
        ).gte("created_at", cutoff).execute().data or []

        monthly_users: Counter = Counter()
        for u in users:
            monthly_users[str(u["created_at"])[:7]] += 1

        daily_verifications: Counter = Counter()
        treatment_freq: Counter = Counter()
        outcomes: Counter = Counter()
        for s in sims:
            daily_verifications[str(s["created_at"])[:10]] += 1
            treatment_freq[s["treatment_name"]] += 1
            outcomes[s["z3_status"]] += 1

        avg_total = round(sum(float(s["total_expense"]) for s in sims) / len(sims), 2) if sims else 0.0
        avg_payable = round(sum(float(s["estimated_insurer_payable"]) for s in sims) / len(sims), 2) if sims else 0.0

        return {
            "days_filter": days,
            "totals": {
                "registrations": len(users),
                "policy_uploads": len(policies),
                "verifications": len(sims),
                "avg_hospital_expense": avg_total,
                "avg_insurer_payable": avg_payable,
            },
            "monthly_registrations": [{"month": k, "count": v} for k, v in sorted(monthly_users.items())],
            "verifications_over_time": [{"date": k, "count": v} for k, v in sorted(daily_verifications.items())],
            "top_treatments": [{"treatment": k, "count": v} for k, v in treatment_freq.most_common(8)],
            "verification_outcomes": [{"status": k, "count": v} for k, v in outcomes.items()],
        }
