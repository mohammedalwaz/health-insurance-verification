"""Hospitalization cost estimation using illustrative Indian healthcare data in Supabase."""

from typing import Any, Dict, List, Optional
from .database import DatabaseService


ILLUSTRATIVE_DISCLAIMER = (
    "Illustrative Indian healthcare cost estimates for educational simulation only. "
    "Actual hospital bills vary by city, hospital tier, clinical complexity, and room category."
)


def get_treatments_with_costs(db: DatabaseService) -> List[Dict[str, Any]]:
    """Return all treatments from Supabase."""
    return db.list_treatments()


def get_cost_estimates_for_treatment(
    db: DatabaseService, treatment_id: str
) -> Optional[Dict[str, Any]]:
    """Fetch Low, Average, and High illustrative cost breakdown for a treatment."""
    treatment = db.get_treatment_by_id(treatment_id)
    if not treatment:
        return None
    rows = db.get_treatment_costs(treatment_id)
    categories: List[Dict[str, Any]] = []
    totals = {"low": 0.0, "average": 0.0, "high": 0.0}

    for row in rows:
        cat_info = row.get("expense_categories") or {}
        low_v = float(row["low_estimate"])
        avg_v = float(row["average_estimate"])
        high_v = float(row["high_estimate"])
        totals["low"] += low_v
        totals["average"] += avg_v
        totals["high"] += high_v
        categories.append(
            {
                "category_code": cat_info.get("code"),
                "category_name": cat_info.get("name"),
                "display_order": cat_info.get("display_order", 0),
                "low_estimate": low_v,
                "average_estimate": avg_v,
                "high_estimate": high_v,
                "notes": row.get("notes"),
            }
        )

    categories.sort(key=lambda c: c["display_order"])
    return {
        "treatment": treatment,
        "categories": categories,
        "totals": totals,
        "currency": "INR",
        "is_illustrative": True,
        "disclaimer": ILLUSTRATIVE_DISCLAIMER,
    }
