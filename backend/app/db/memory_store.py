"""In-memory FinanceRepository for fast, isolated unit and integration testing."""

from copy import deepcopy
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4


DEFAULT_CATEGORIES: List[Dict[str, Any]] = [
    {"id": "cat-food", "user_id": None, "name": "Food", "type": "expense", "icon": "utensils", "color": "#10B981", "is_essential": True, "is_default": True},
    {"id": "cat-groceries", "user_id": None, "name": "Groceries", "type": "expense", "icon": "shopping-basket", "color": "#059669", "is_essential": True, "is_default": True},
    {"id": "cat-travel", "user_id": None, "name": "Travel", "type": "expense", "icon": "car", "color": "#3B82F6", "is_essential": True, "is_default": True},
    {"id": "cat-bills", "user_id": None, "name": "Bills", "type": "expense", "icon": "receipt", "color": "#F59E0B", "is_essential": True, "is_default": True},
    {"id": "cat-rent", "user_id": None, "name": "Rent", "type": "expense", "icon": "home", "color": "#6366F1", "is_essential": True, "is_default": True},
    {"id": "cat-health", "user_id": None, "name": "Health", "type": "expense", "icon": "heart-pulse", "color": "#EF4444", "is_essential": True, "is_default": True},
    {"id": "cat-education", "user_id": None, "name": "Education", "type": "expense", "icon": "graduation-cap", "color": "#8B5CF6", "is_essential": True, "is_default": True},
    {"id": "cat-shopping", "user_id": None, "name": "Shopping", "type": "expense", "icon": "shopping-bag", "color": "#EC4899", "is_essential": False, "is_default": True},
    {"id": "cat-entertainment", "user_id": None, "name": "Entertainment", "type": "expense", "icon": "film", "color": "#A855F7", "is_essential": False, "is_default": True},
    {"id": "cat-subscriptions", "user_id": None, "name": "Subscriptions", "type": "expense", "icon": "repeat", "color": "#64748B", "is_essential": False, "is_default": True},
    {"id": "cat-other-exp", "user_id": None, "name": "Other", "type": "expense", "icon": "tag", "color": "#94A3B8", "is_essential": False, "is_default": True},
    {"id": "cat-salary", "user_id": None, "name": "Salary", "type": "income", "icon": "briefcase", "color": "#10B981", "is_essential": True, "is_default": True},
    {"id": "cat-freelance", "user_id": None, "name": "Freelance", "type": "income", "icon": "laptop", "color": "#0EA5E9", "is_essential": False, "is_default": True},
    {"id": "cat-investment", "user_id": None, "name": "Investment", "type": "income", "icon": "trending-up", "color": "#8B5CF6", "is_essential": False, "is_default": True},
    {"id": "cat-gift", "user_id": None, "name": "Gift", "type": "income", "icon": "gift", "color": "#EC4899", "is_essential": False, "is_default": True},
    {"id": "cat-refund", "user_id": None, "name": "Refund", "type": "income", "icon": "rotate-ccw", "color": "#14B8A6", "is_essential": False, "is_default": True},
    {"id": "cat-other-inc", "user_id": None, "name": "Other", "type": "income", "icon": "plus-circle", "color": "#64748B", "is_essential": False, "is_default": True},
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _to_iso_date(value: Any) -> str:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, datetime):
        return value.date().isoformat()
    return str(value)[:10]


class InMemoryStore:
    """Thread/test-friendly in-memory store with strict user_id row-level isolation."""

    def __init__(self) -> None:
        self.categories: List[Dict[str, Any]] = deepcopy(DEFAULT_CATEGORIES)
        self.transactions: List[Dict[str, Any]] = []
        self.budgets: List[Dict[str, Any]] = []
        self.survival_plans: List[Dict[str, Any]] = []
        self.savings_goals: List[Dict[str, Any]] = []
        self.chat_history: List[Dict[str, Any]] = []
        self.notifications: List[Dict[str, Any]] = []

    def list_categories(self, user_id: str) -> List[Dict[str, Any]]:
        return [deepcopy(c) for c in self.categories if c["user_id"] is None or c["user_id"] == user_id]

    def get_transaction_by_idempotency_key(self, user_id: str, idempotency_key: str) -> Optional[Dict[str, Any]]:
        for tx in self.transactions:
            if tx["user_id"] == user_id and tx.get("idempotency_key") == idempotency_key:
                return deepcopy(tx)
        return None

    def create_transaction(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        idem = data.get("idempotency_key")
        if idem:
            existing = self.get_transaction_by_idempotency_key(user_id, idem)
            if existing:
                return existing
        now = _now_iso()
        row = {
            "id": str(uuid4()),
            "user_id": user_id,
            "type": data["type"],
            "amount": round(float(data["amount"]), 2),
            "category_id": data.get("category_id"),
            "category": data["category"],
            "description": data.get("description", ""),
            "date": _to_iso_date(data.get("date") or date.today()),
            "payment_method": data.get("payment_method"),
            "idempotency_key": idem,
            "source": data.get("source", "manual"),
            "created_at": now,
            "updated_at": now,
        }
        self.transactions.append(row)
        return deepcopy(row)

    def get_transaction(self, user_id: str, transaction_id: str) -> Optional[Dict[str, Any]]:
        for tx in self.transactions:
            if tx["user_id"] == user_id and tx["id"] == transaction_id:
                return deepcopy(tx)
        return None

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
        rows = [tx for tx in self.transactions if tx["user_id"] == user_id]
        if start_date:
            s = start_date.isoformat()
            rows = [tx for tx in rows if tx["date"] >= s]
        if end_date:
            e = end_date.isoformat()
            rows = [tx for tx in rows if tx["date"] <= e]
        if category:
            cat_l = category.strip().lower()
            rows = [tx for tx in rows if tx["category"].strip().lower() == cat_l]
        if tx_type:
            rows = [tx for tx in rows if tx["type"] == tx_type]
        if search:
            q = search.strip().lower()
            rows = [
                tx
                for tx in rows
                if q in tx["description"].lower() or q in tx["category"].lower()
            ]
        rows.sort(key=lambda r: (r["date"], r["created_at"]), reverse=True)
        return [deepcopy(r) for r in rows[:limit]]

    def update_transaction(self, user_id: str, transaction_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        for tx in self.transactions:
            if tx["user_id"] == user_id and tx["id"] == transaction_id:
                for k, v in updates.items():
                    if v is not None:
                        tx[k] = _to_iso_date(v) if k == "date" else v
                tx["updated_at"] = _now_iso()
                return deepcopy(tx)
        return None

    def delete_transaction(self, user_id: str, transaction_id: str) -> bool:
        for i, tx in enumerate(self.transactions):
            if tx["user_id"] == user_id and tx["id"] == transaction_id:
                self.transactions.pop(i)
                return True
        return False

    def upsert_budget(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        cat_l = data["category"].strip().lower()
        for b in self.budgets:
            if b["user_id"] == user_id and b["category"].strip().lower() == cat_l and b["month_key"] == data["month_key"]:
                b["category"] = data["category"]
                b["amount_limit"] = round(float(data["amount_limit"]), 2)
                b["alert_threshold_pct"] = data.get("alert_threshold_pct", 80)
                b["updated_at"] = _now_iso()
                return deepcopy(b)
        now = _now_iso()
        row = {
            "id": str(uuid4()),
            "user_id": user_id,
            "category": data["category"],
            "month_key": data["month_key"],
            "amount_limit": round(float(data["amount_limit"]), 2),
            "alert_threshold_pct": data.get("alert_threshold_pct", 80),
            "created_at": now,
            "updated_at": now,
        }
        self.budgets.append(row)
        return deepcopy(row)

    def list_budgets(self, user_id: str, month_key: Optional[str] = None, category: Optional[str] = None) -> List[Dict[str, Any]]:
        rows = [b for b in self.budgets if b["user_id"] == user_id]
        if month_key:
            rows = [b for b in rows if b["month_key"] == month_key]
        if category:
            cat_l = category.strip().lower()
            rows = [b for b in rows if b["category"].strip().lower() == cat_l]
        rows.sort(key=lambda r: r["category"].lower())
        return [deepcopy(r) for r in rows]

    def delete_budget(self, user_id: str, budget_id: str) -> bool:
        for i, b in enumerate(self.budgets):
            if b["user_id"] == user_id and b["id"] == budget_id:
                self.budgets.pop(i)
                return True
        return False

    def save_survival_plan(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        for p in self.survival_plans:
            if p["user_id"] == user_id and p.get("is_active"):
                p["is_active"] = False
                p["updated_at"] = _now_iso()
        now = _now_iso()
        row = {
            "id": str(uuid4()),
            "user_id": user_id,
            **deepcopy(data),
            "start_date": _to_iso_date(data.get("start_date") or date.today()),
            "next_income_date": _to_iso_date(data["next_income_date"]),
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }
        self.survival_plans.append(row)
        return deepcopy(row)

    def get_active_survival_plan(self, user_id: str) -> Optional[Dict[str, Any]]:
        active = [p for p in self.survival_plans if p["user_id"] == user_id and p.get("is_active")]
        if not active:
            return None
        active.sort(key=lambda r: r["updated_at"], reverse=True)
        return deepcopy(active[0])

    def update_survival_plan(self, user_id: str, plan_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        for p in self.survival_plans:
            if p["user_id"] == user_id and p["id"] == plan_id:
                for k, v in updates.items():
                    if k in ("start_date", "next_income_date") and v is not None:
                        p[k] = _to_iso_date(v)
                    else:
                        p[k] = v
                p["updated_at"] = _now_iso()
                return deepcopy(p)
        return None

    def create_savings_goal(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        now = _now_iso()
        target_date = data.get("target_date")
        row = {
            "id": str(uuid4()),
            "user_id": user_id,
            "name": data["name"],
            "target_amount": round(float(data["target_amount"]), 2),
            "saved_amount": round(float(data.get("saved_amount", 0)), 2),
            "target_date": _to_iso_date(target_date) if target_date else None,
            "status": "completed" if float(data.get("saved_amount", 0)) >= float(data["target_amount"]) else "active",
            "created_at": now,
            "updated_at": now,
        }
        self.savings_goals.append(row)
        return deepcopy(row)

    def list_savings_goals(self, user_id: str) -> List[Dict[str, Any]]:
        rows = [g for g in self.savings_goals if g["user_id"] == user_id]
        rows.sort(key=lambda r: r["created_at"], reverse=True)
        return [deepcopy(r) for r in rows]

    def get_savings_goal(self, user_id: str, goal_id: str) -> Optional[Dict[str, Any]]:
        for g in self.savings_goals:
            if g["user_id"] == user_id and g["id"] == goal_id:
                return deepcopy(g)
        return None

    def contribute_savings_goal(self, user_id: str, goal_id: str, amount: float) -> Optional[Dict[str, Any]]:
        for g in self.savings_goals:
            if g["user_id"] == user_id and g["id"] == goal_id:
                g["saved_amount"] = round(float(g["saved_amount"]) + float(amount), 2)
                if g["saved_amount"] >= float(g["target_amount"]):
                    g["status"] = "completed"
                g["updated_at"] = _now_iso()
                return deepcopy(g)
        return None

    def delete_savings_goal(self, user_id: str, goal_id: str) -> bool:
        for i, g in enumerate(self.savings_goals):
            if g["user_id"] == user_id and g["id"] == goal_id:
                self.savings_goals.pop(i)
                return True
        return False

    def get_chat_by_client_message_id(self, user_id: str, role: str, client_message_id: str) -> Optional[Dict[str, Any]]:
        for m in self.chat_history:
            if m["user_id"] == user_id and m["role"] == role and m.get("client_message_id") == client_message_id:
                return deepcopy(m)
        return None

    def add_chat_message(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        row = {
            "id": str(uuid4()),
            "user_id": user_id,
            "role": data["role"],
            "content": data["content"],
            "cards": deepcopy(data.get("cards", [])),
            "tool_calls": deepcopy(data.get("tool_calls", [])),
            "client_message_id": data.get("client_message_id"),
            "created_at": _now_iso(),
        }
        self.chat_history.append(row)
        return deepcopy(row)

    def list_chat_history(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        rows = [m for m in self.chat_history if m["user_id"] == user_id]
        rows.sort(key=lambda r: r["created_at"])
        return [deepcopy(r) for r in rows[-limit:]]

    def clear_chat_history(self, user_id: str) -> int:
        before = len(self.chat_history)
        self.chat_history = [m for m in self.chat_history if m["user_id"] != user_id]
        return before - len(self.chat_history)

    def sync_chat_transaction(
        self,
        user_id: str,
        transaction_id: str,
        updated_tx: Optional[Dict[str, Any]] = None,
        deleted: bool = False,
        formatted_amount: Optional[str] = None,
    ) -> None:
        for m in self.chat_history:
            if m["user_id"] != user_id or m.get("role") != "assistant":
                continue
            cards = m.get("cards") or []
            for idx, card in enumerate(cards):
                cdata = card.get("data") or {}
                if cdata.get("id") != transaction_id:
                    continue
                if card.get("type") not in (
                    "transaction_confirmation",
                    "transaction_updated",
                    "delete_confirmation_required",
                ):
                    continue
                if deleted:
                    cards[idx] = {
                        "type": "transaction_deleted",
                        "title": "Transaction Deleted",
                        "data": {
                            "id": transaction_id,
                            "description": cdata.get("description", ""),
                            "amount": cdata.get("amount", 0),
                        },
                    }
                elif updated_tx:
                    merged = {**cdata, **updated_tx}
                    if formatted_amount:
                        merged["formatted_amount"] = formatted_amount
                    card["data"] = merged

    def add_notification(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        row = {
            "id": str(uuid4()),
            "user_id": user_id,
            "type": data["type"],
            "title": data["title"],
            "message": data["message"],
            "is_read": False,
            "metadata": deepcopy(data.get("metadata", {})),
            "created_at": _now_iso(),
        }
        self.notifications.append(row)
        return deepcopy(row)

    def list_notifications(self, user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        rows = [n for n in self.notifications if n["user_id"] == user_id]
        rows.sort(key=lambda r: r["created_at"], reverse=True)
        return [deepcopy(r) for r in rows[:limit]]

    def mark_notification_read(self, user_id: str, notification_id: str) -> bool:
        for n in self.notifications:
            if n["user_id"] == user_id and n["id"] == notification_id:
                n["is_read"] = True
                return True
        return False
