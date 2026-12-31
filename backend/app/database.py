"""Supabase PostgreSQL database client and repository helpers."""

from typing import Any, Dict, List, Optional
from supabase import Client, create_client
from .config import get_settings


def get_supabase_client() -> Optional[Client]:
    """Create a Supabase client if credentials are configured."""
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_key:
        return None
    return create_client(settings.supabase_url, settings.supabase_key)


class DatabaseService:
    """Data access layer for public schema tables in Supabase."""

    def __init__(self, client: Optional[Client] = None) -> None:
        self.client = client or get_supabase_client()

    @property
    def is_connected(self) -> bool:
        return self.client is not None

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

    def create_policy(self, policy_data: Dict[str, Any]) -> Dict[str, Any]:
        if not self.client:
            raise RuntimeError("Supabase client is not configured.")
        res = self.client.table("insurance_policies").insert(policy_data).execute()
        if not res.data:
            raise RuntimeError("Failed to insert policy into Supabase.")
        created = res.data[0]
        self._sync_policy_rules(created["id"], created)
        return created

    def update_policy(self, policy_id: str, policy_data: Dict[str, Any]) -> Dict[str, Any]:
        if not self.client:
            raise RuntimeError("Supabase client is not configured.")
        res = (
            self.client.table("insurance_policies")
            .update(policy_data)
            .eq("id", policy_id)
            .execute()
        )
        if not res.data:
            raise RuntimeError(f"Policy {policy_id} not found.")
        updated = res.data[0]
        self._sync_policy_rules(policy_id, updated)
        return updated

    def list_policies(self, limit: int = 20) -> List[Dict[str, Any]]:
        if not self.client:
            return []
        res = (
            self.client.table("insurance_policies")
            .select("*")
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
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

    def _sync_policy_rules(self, policy_id: str, policy: Dict[str, Any]) -> None:
        """Persist normalized policy_rules rows separated from calculation logic."""
        if not self.client:
            return
        self.client.table("policy_rules").delete().eq("policy_id", policy_id).execute()
        rules: List[Dict[str, Any]] = [
            {
                "policy_id": policy_id,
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
                    "rule_code": "ICU_DAILY_CAP",
                    "rule_category": "icu_limit",
                    "rule_name": "Daily ICU Limit",
                    "rule_operator": "lte",
                    "threshold_value": float(policy["icu_limit_per_day"]),
                    "threshold_unit": "INR",
                    "description": "Maximum eligible ICU charges per day.",
                }
            )
        self.client.table("policy_rules").insert(rules).execute()

    def save_simulation(self, sim_data: Dict[str, Any]) -> Dict[str, Any]:
        if not self.client:
            raise RuntimeError("Supabase client is not configured.")
        res = self.client.table("simulations").insert(sim_data).execute()
        if not res.data:
            raise RuntimeError("Failed to save simulation.")
        return res.data[0]

    def list_simulations(self, limit: int = 20) -> List[Dict[str, Any]]:
        if not self.client:
            return []
        res = (
            self.client.table("simulations")
            .select("*")
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return res.data or []
