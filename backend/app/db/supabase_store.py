"""Supabase PostgreSQL implementation of FinanceRepository (strictly user_id scoped)."""

from datetime import date, datetime, timezone
import logging
from typing import Any, Dict, List, Optional
from supabase import Client, create_client

from app.config import Settings

logger = logging.getLogger(__name__)


def _serialize_dates(payload: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in payload.items():
        if isinstance(v, (date, datetime)):
            out[k] = v.isoformat()
        else:
            out[k] = v
    return out


class SupabaseStore:
    """Production repository backed by Supabase PostgREST using service-role key + strict user_id filters."""

    def __init__(self, settings: Settings):
        if not settings.supabase_url or not settings.supabase_service_role_key:
            raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be configured.")
        self.client: Client = create_client(settings.supabase_url, settings.supabase_service_role_key)

    # ------------------------------------------------------------------
    # Categories
    # ------------------------------------------------------------------
    def list_categories(self, user_id: str) -> List[Dict[str, Any]]:
        resp = (
            self.client.table("categories")
            .select("*")
            .or_(f"user_id.is.null,user_id.eq.{user_id}")
            .order("is_default", desc=True)
            .order("name")
            .execute()
        )
        return resp.data or []

    # ------------------------------------------------------------------
    # Transactions
    # ------------------------------------------------------------------
    def get_transaction_by_idempotency_key(self, user_id: str, idempotency_key: str) -> Optional[Dict[str, Any]]:
        resp = (
            self.client.table("transactions")
            .select("*")
            .eq("user_id", user_id)
            .eq("idempotency_key", idempotency_key)
            .limit(1)
            .execute()
        )
        rows = resp.data or []
        return rows[0] if rows else None

    def create_transaction(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        payload = _serialize_dates({**data, "user_id": user_id})
        resp = self.client.table("transactions").insert(payload).execute()
        return resp.data[0]

    def get_transaction(self, user_id: str, transaction_id: str) -> Optional[Dict[str, Any]]:
        resp = (
            self.client.table("transactions")
            .select("*")
            .eq("user_id", user_id)
            .eq("id", transaction_id)
            .limit(1)
            .execute()
        )
        rows = resp.data or []
        return rows[0] if rows else None

    def list_transactions(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        category: Optional[str] = None,
        tx_type: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        q = self.client.table("transactions").select("*").eq("user_id", user_id)
        if start_date:
            q = q.gte("date", start_date.isoformat())
        if end_date:
            q = q.lte("date", end_date.isoformat())
        if category:
            q = q.ilike("category", category)
        if tx_type:
            q = q.eq("type", tx_type)
        if search:
            term = search.replace(",", " ").strip()
            q = q.or_(f"description.ilike.%{term}%,category.ilike.%{term}%")
        resp = q.order("date", desc=True).order("created_at", desc=True).limit(limit).execute()
        return resp.data or []

    def update_transaction(self, user_id: str, transaction_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        clean = _serialize_dates({k: v for k, v in updates.items() if v is not None})
        if not clean:
            return self.get_transaction(user_id, transaction_id)
        resp = (
            self.client.table("transactions")
            .update(clean)
            .eq("user_id", user_id)
            .eq("id", transaction_id)
            .execute()
        )
        rows = resp.data or []
        return rows[0] if rows else None

    def delete_transaction(self, user_id: str, transaction_id: str) -> bool:
        resp = (
            self.client.table("transactions")
            .delete()
            .eq("user_id", user_id)
            .eq("id", transaction_id)
            .execute()
        )
        return bool(resp.data)

    # ------------------------------------------------------------------
    # Budgets
    # ------------------------------------------------------------------
    def upsert_budget(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        existing = (
            self.client.table("budgets")
            .select("*")
            .eq("user_id", user_id)
            .ilike("category", data["category"])
            .eq("month_key", data["month_key"])
            .limit(1)
            .execute()
        ).data or []

        if existing:
            budget_id = existing[0]["id"]
            resp = (
                self.client.table("budgets")
                .update(
                    {
                        "category": data["category"],
                        "amount_limit": data["amount_limit"],
                        "alert_threshold_pct": data.get("alert_threshold_pct", 80),
                    }
                )
                .eq("user_id", user_id)
                .eq("id", budget_id)
                .execute()
            )
            return resp.data[0]

        payload = {**data, "user_id": user_id}
        resp = self.client.table("budgets").insert(payload).execute()
        return resp.data[0]

    def list_budgets(self, user_id: str, month_key: Optional[str] = None, category: Optional[str] = None) -> List[Dict[str, Any]]:
        q = self.client.table("budgets").select("*").eq("user_id", user_id)
        if month_key:
            q = q.eq("month_key", month_key)
        if category:
            q = q.ilike("category", category)
        resp = q.order("category").execute()
        return resp.data or []

    def delete_budget(self, user_id: str, budget_id: str) -> bool:
        resp = self.client.table("budgets").delete().eq("user_id", user_id).eq("id", budget_id).execute()
        return bool(resp.data)

    # ------------------------------------------------------------------
    # Survival Plans
    # ------------------------------------------------------------------
    def save_survival_plan(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        self.client.table("survival_plans").update({"is_active": False}).eq("user_id", user_id).eq("is_active", True).execute()
        payload = _serialize_dates({**data, "user_id": user_id, "is_active": True})
        resp = self.client.table("survival_plans").insert(payload).execute()
        return resp.data[0]

    def get_active_survival_plan(self, user_id: str) -> Optional[Dict[str, Any]]:
        resp = (
            self.client.table("survival_plans")
            .select("*")
            .eq("user_id", user_id)
            .eq("is_active", True)
            .order("updated_at", desc=True)
            .limit(1)
            .execute()
        )
        rows = resp.data or []
        return rows[0] if rows else None

    def update_survival_plan(self, user_id: str, plan_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        clean = _serialize_dates(updates)
        resp = (
            self.client.table("survival_plans")
            .update(clean)
            .eq("user_id", user_id)
            .eq("id", plan_id)
            .execute()
        )
        rows = resp.data or []
        return rows[0] if rows else None

    # ------------------------------------------------------------------
    # Savings Goals
    # ------------------------------------------------------------------
    def create_savings_goal(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        payload = _serialize_dates({**data, "user_id": user_id})
        resp = self.client.table("savings_goals").insert(payload).execute()
        return resp.data[0]

    def list_savings_goals(self, user_id: str) -> List[Dict[str, Any]]:
        resp = self.client.table("savings_goals").select("*").eq("user_id", user_id).order("created_at", desc=True).execute()
        return resp.data or []

    def get_savings_goal(self, user_id: str, goal_id: str) -> Optional[Dict[str, Any]]:
        resp = (
            self.client.table("savings_goals")
            .select("*")
            .eq("user_id", user_id)
            .eq("id", goal_id)
            .limit(1)
            .execute()
        )
        rows = resp.data or []
        return rows[0] if rows else None

    def contribute_savings_goal(self, user_id: str, goal_id: str, amount: float) -> Optional[Dict[str, Any]]:
        try:
            resp = self.client.rpc(
                "contribute_to_savings_goal_atomic",
                {"p_user_id": user_id, "p_goal_id": goal_id, "p_amount": amount},
            ).execute()
            if resp.data:
                return resp.data if isinstance(resp.data, dict) else resp.data[0]
        except Exception as exc:
            logger.warning("RPC contribute_to_savings_goal_atomic fallback: %s", exc)
        goal = self.get_savings_goal(user_id, goal_id)
        if not goal:
            return None
        new_saved = round(float(goal["saved_amount"]) + float(amount), 2)
        new_status = "completed" if new_saved >= float(goal["target_amount"]) else goal.get("status", "active")
        resp = (
            self.client.table("savings_goals")
            .update({"saved_amount": new_saved, "status": new_status, "updated_at": datetime.now(timezone.utc).isoformat()})
            .eq("user_id", user_id)
            .eq("id", goal_id)
            .execute()
        )
        rows = resp.data or []
        return rows[0] if rows else None

    def delete_savings_goal(self, user_id: str, goal_id: str) -> bool:
        resp = self.client.table("savings_goals").delete().eq("user_id", user_id).eq("id", goal_id).execute()
        return bool(resp.data)

    # ------------------------------------------------------------------
    # Chat History
    # ------------------------------------------------------------------
    def get_chat_by_client_message_id(self, user_id: str, role: str, client_message_id: str) -> Optional[Dict[str, Any]]:
        resp = (
            self.client.table("chat_history")
            .select("*")
            .eq("user_id", user_id)
            .eq("role", role)
            .eq("client_message_id", client_message_id)
            .limit(1)
            .execute()
        )
        rows = resp.data or []
        return rows[0] if rows else None

    def add_chat_message(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        payload = _serialize_dates({**data, "user_id": user_id})
        resp = self.client.table("chat_history").insert(payload).execute()
        return resp.data[0]

    def list_chat_history(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        resp = (
            self.client.table("chat_history")
            .select("*")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        rows = resp.data or []
        rows.reverse()
        return rows

    def clear_chat_history(self, user_id: str) -> int:
        resp = self.client.table("chat_history").delete().eq("user_id", user_id).execute()
        return len(resp.data or [])

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------
    def add_notification(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        payload = _serialize_dates({**data, "user_id": user_id})
        resp = self.client.table("notifications").insert(payload).execute()
        return resp.data[0]

    def list_notifications(self, user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        resp = (
            self.client.table("notifications")
            .select("*")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return resp.data or []

    def mark_notification_read(self, user_id: str, notification_id: str) -> bool:
        resp = (
            self.client.table("notifications")
            .update({"is_read": True})
            .eq("user_id", user_id)
            .eq("id", notification_id)
            .execute()
        )
        return bool(resp.data)
