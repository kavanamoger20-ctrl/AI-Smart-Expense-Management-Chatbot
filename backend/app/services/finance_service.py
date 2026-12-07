"""Deterministic financial logic and tool implementations for SpendSense AI.

ALL balances, totals, budgets, survival limits, affordability verdicts, outlier
detections, and savings math are computed strictly here from real DB records.
"""

from collections import defaultdict
from datetime import date, timedelta
import hashlib
import math
import statistics
import time
from typing import Any, Dict, List, Optional, Tuple

from app.db.repository import FinanceRepository
from app.schemas import (
    BudgetUpsert,
    SavingsGoalCreate,
    SimulatePurchaseRequest,
    SurvivalCalculateRequest,
    TransactionCreate,
    TransactionUpdate,
)
from app.utils.currency import format_inr, parse_indian_amount, parse_relative_date


_CATEGORY_KEYWORDS: Dict[str, List[str]] = {
    "Food": [
        "lunch", "dinner", "breakfast", "tea", "chai", "coffee", "snack", "snacks",
        "biryani", "pizza", "burger", "dosa", "idli", "samosa", "restaurant", "cafe",
        "swiggy", "zomato", "food", "meal", "tiffin", "canteen", "dhaba", "ice cream",
    ],
    "Groceries": [
        "grocery", "groceries", "milk", "bread", "vegetables", "veggies", "fruits",
        "blinkit", "zepto", "instamart", "bigbasket", "dmart", "supermarket", "ration", "eggs",
    ],
    "Travel": [
        "auto", "rickshaw", "cab", "uber", "ola", "rapido", "metro", "bus", "train",
        "flight", "petrol", "diesel", "fuel", "ticket", "toll", "parking", "travel", "commute",
    ],
    "Bills": [
        "electricity", "power", "water", "gas", "wifi", "internet", "broadband",
        "recharge", "mobile", "phone", "dth", "bill", "utility", "postpaid", "prepaid",
    ],
    "Rent": ["rent", "pg", "hostel", "maintenance", "flat", "housing"],
    "Health": [
        "medicine", "pharmacy", "medical", "doctor", "hospital", "clinic", "lab",
        "checkup", "dental", "gym", "fitness", "health", "apollo", "1mg", "pharmeasy",
    ],
    "Education": [
        "book", "books", "course", "tuition", "fees", "exam", "udemy", "coursera",
        "stationery", "college", "school", "coaching", "education",
    ],
    "Shopping": [
        "shoes", "sneakers", "shirt", "jeans", "clothes", "dress", "headphones",
        "earphones", "watch", "laptop", "phone", "gadget", "amazon", "flipkart",
        "myntra", "ajio", "mall", "shopping", "bag",
    ],
    "Entertainment": [
        "movie", "cinema", "pvr", "inox", "bookmyshow", "concert", "game", "gaming",
        "outing", "party", "club", "bowling", "entertainment", "park",
    ],
    "Subscriptions": [
        "subscription", "membership", "netflix", "spotify", "prime", "hotstar",
        "youtube", "icloud", "google one", "saas", "plan",
    ],
    "Salary": ["salary", "paycheck", "stipend", "payroll", "wages"],
    "Freelance": ["freelance", "client", "project", "consulting", "gig", "invoice"],
    "Investment": ["dividend", "interest", "mutual fund", "stock", "fd", "investment", "returns"],
    "Gift": ["gift", "pocket money", "bonus", "reward"],
    "Refund": ["refund", "cashback", "reimbursement", "return"],
}

_DISCRETIONARY_CATEGORIES = {"entertainment", "shopping", "subscriptions"}


def _month_key(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def _month_bounds(year: int, month: int) -> Tuple[date, date]:
    start = date(year, month, 1)
    if month == 12:
        end = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        end = date(year, month + 1, 1) - timedelta(days=1)
    return start, end


def _prev_month(year: int, month: int) -> Tuple[int, int]:
    if month == 1:
        return year - 1, 12
    return year, month - 1


class FinanceService:
    """User-scoped deterministic finance engine backed by FinanceRepository."""

    def __init__(self, repo: FinanceRepository) -> None:
        self.repo = repo

    # ------------------------------------------------------------------
    # Categorization & Idempotency Helpers
    # ------------------------------------------------------------------
    def resolve_category(
        self,
        user_id: str,
        tx_type: str,
        requested_category: Optional[str],
        description: str,
    ) -> Tuple[str, Optional[str], bool]:
        categories = self.repo.list_categories(user_id)
        typed_cats = [c for c in categories if c["type"] == tx_type]
        cat_by_lower = {c["name"].strip().lower(): c for c in typed_cats}

        if requested_category:
            req_clean = requested_category.strip().lower()
            if req_clean and req_clean != "other" and req_clean in cat_by_lower:
                c = cat_by_lower[req_clean]
                return c["name"], c["id"], bool(c.get("is_essential", False))

        text = f"{requested_category or ''} {description}".lower()
        for candidate_name, keywords in _CATEGORY_KEYWORDS.items():
            if any(kw in text for kw in keywords):
                c = cat_by_lower.get(candidate_name.lower())
                if c:
                    return c["name"], c["id"], bool(c.get("is_essential", False))

        other = cat_by_lower.get("other")
        if other:
            return other["name"], other["id"], bool(other.get("is_essential", False))
        return ("Other", None, False)

    @staticmethod
    def build_idempotency_key(
        user_id: str,
        tx_type: str,
        amount: float,
        description: str,
        tx_date: date,
        client_message_id: Optional[str] = None,
        item_index: int = 0,
    ) -> str:
        if client_message_id:
            raw = f"{user_id}:msg:{client_message_id}:{item_index}"
        else:
            window = int(time.time() // 10)
            raw = f"{user_id}:{tx_type}:{amount:.2f}:{description.strip().lower()}:{tx_date.isoformat()}:{window}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    # ------------------------------------------------------------------
    # Tool 1: Add Transaction
    # ------------------------------------------------------------------
    def add_transaction(
        self,
        user_id: str,
        payload: TransactionCreate,
        client_message_id: Optional[str] = None,
        item_index: int = 0,
    ) -> Dict[str, Any]:
        tx_date = payload.date or date.today()
        amount = round(float(payload.amount), 2)
        cat_name, cat_id, _ = self.resolve_category(
            user_id, payload.type, payload.category, payload.description
        )

        idem_key = payload.idempotency_key or self.build_idempotency_key(
            user_id=user_id,
            tx_type=payload.type,
            amount=amount,
            description=payload.description,
            tx_date=tx_date,
            client_message_id=client_message_id,
            item_index=item_index,
        )

        existing = self.repo.get_transaction_by_idempotency_key(user_id, idem_key)
        if existing:
            return {
                "transaction": existing,
                "deduplicated": True,
                "survival_plan": self.recalculate_active_survival_plan(user_id),
                "budget_alert": None,
            }

        created = self.repo.create_transaction(
            user_id,
            {
                "type": payload.type,
                "amount": amount,
                "category_id": cat_id,
                "category": cat_name,
                "description": payload.description or cat_name,
                "date": tx_date,
                "payment_method": payload.payment_method,
                "idempotency_key": idem_key,
                "source": payload.source,
            },
        )

        # Recalculate active survival plan automatically after every new transaction
        delta = amount if payload.type == "income" else -amount
        updated_survival = self.recalculate_active_survival_plan(user_id, balance_delta=delta)

        # Check budget alert if expense
        budget_alert = None
        if payload.type == "expense":
            statuses = self.get_budget_status(user_id, category=cat_name, month_key=_month_key(tx_date))
            if statuses and statuses[0]["status"] in ("warning", "exceeded"):
                budget_alert = statuses[0]["alert"]
                self.repo.add_notification(
                    user_id,
                    {
                        "type": "budget_alert",
                        "title": f"{cat_name} budget {statuses[0]['status']}",
                        "message": budget_alert or "",
                        "metadata": {"category": cat_name, "percent_used": statuses[0]["percent_used"]},
                    },
                )

        if updated_survival and updated_survival.get("shortage_warning"):
            self.repo.add_notification(
                user_id,
                {
                    "type": "survival_warning",
                    "title": "Money Survival Mode Alert",
                    "message": (
                        f"Your daily survival limit is now {format_inr(updated_survival['daily_limit'])}/day "
                        f"for {updated_survival['remaining_days']} remaining days."
                    ),
                    "metadata": {"daily_limit": updated_survival["daily_limit"]},
                },
            )

        return {
            "transaction": created,
            "deduplicated": False,
            "survival_plan": updated_survival,
            "budget_alert": budget_alert,
        }

    # ------------------------------------------------------------------
    # Tool 2: Update / Change Category / Delete Transaction
    # ------------------------------------------------------------------
    def _resolve_target_transaction(
        self, user_id: str, transaction_id: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        if transaction_id and transaction_id.lower() not in ("last", "latest", "recent"):
            return self.repo.get_transaction(user_id, transaction_id)
        recent = self.repo.list_transactions(user_id, limit=1)
        return recent[0] if recent else None

    def update_transaction(
        self,
        user_id: str,
        transaction_id: Optional[str],
        updates: TransactionUpdate,
    ) -> Optional[Dict[str, Any]]:
        existing = self._resolve_target_transaction(user_id, transaction_id)
        if not existing:
            return None

        old_signed = float(existing["amount"]) if existing["type"] == "income" else -float(existing["amount"])
        patch: Dict[str, Any] = {}
        new_type = updates.type or existing["type"]
        new_desc = updates.description if updates.description is not None else existing["description"]
        if updates.type is not None:
            patch["type"] = updates.type
        if updates.amount is not None:
            patch["amount"] = round(float(updates.amount), 2)
        if updates.description is not None:
            patch["description"] = updates.description
        if updates.date is not None:
            patch["date"] = updates.date
        if updates.payment_method is not None:
            patch["payment_method"] = updates.payment_method
        if updates.category is not None:
            cat_name, cat_id, _ = self.resolve_category(user_id, new_type, updates.category, new_desc)
            patch["category"] = cat_name
            patch["category_id"] = cat_id

        updated = self.repo.update_transaction(user_id, existing["id"], patch)
        if not updated:
            return None

        new_signed = float(updated["amount"]) if updated["type"] == "income" else -float(updated["amount"])
        self.recalculate_active_survival_plan(user_id, balance_delta=new_signed - old_signed)
        sync_fn = getattr(self.repo, "sync_chat_transaction", None)
        if sync_fn:
            sync_fn(
                user_id,
                existing["id"],
                updated_tx=updated,
                formatted_amount=format_inr(updated["amount"]),
            )
        return updated

    def delete_transaction(
        self, user_id: str, transaction_id: Optional[str] = None, confirmed: bool = True
    ) -> Dict[str, Any]:
        target = self._resolve_target_transaction(user_id, transaction_id)
        if not target:
            return {"found": False, "deleted": False, "transaction": None}
        if not confirmed:
            return {
                "found": True,
                "deleted": False,
                "needs_confirmation": True,
                "transaction": target,
            }
        ok = self.repo.delete_transaction(user_id, target["id"])
        if ok:
            signed = float(target["amount"]) if target["type"] == "income" else -float(target["amount"])
            self.recalculate_active_survival_plan(user_id, balance_delta=-signed)
            sync_fn = getattr(self.repo, "sync_chat_transaction", None)
            if sync_fn:
                sync_fn(user_id, target["id"], deleted=True)
        return {"found": True, "deleted": ok, "needs_confirmation": False, "transaction": target}

    # ------------------------------------------------------------------
    # Tool 3: Get Balance
    # ------------------------------------------------------------------
    def get_balance(self, user_id: str, as_of: Optional[date] = None) -> Dict[str, Any]:
        ref = as_of or date.today()
        all_tx = self.repo.list_transactions(user_id, limit=5000)

        total_income = round(sum(float(t["amount"]) for t in all_tx if t["type"] == "income"), 2)
        total_expenses = round(sum(float(t["amount"]) for t in all_tx if t["type"] == "expense"), 2)
        available_balance = round(total_income - total_expenses, 2)

        month_start, month_end = _month_bounds(ref.year, ref.month)
        month_s, month_e = month_start.isoformat(), month_end.isoformat()
        month_tx = [t for t in all_tx if month_s <= str(t["date"])[:10] <= month_e]

        monthly_income = round(sum(float(t["amount"]) for t in month_tx if t["type"] == "income"), 2)
        monthly_expenses = round(sum(float(t["amount"]) for t in month_tx if t["type"] == "expense"), 2)
        monthly_savings = round(monthly_income - monthly_expenses, 2)

        budgets = self.repo.list_budgets(user_id, month_key=_month_key(ref))
        total_budget = round(sum(float(b["amount_limit"]) for b in budgets), 2)
        remaining_budget = round(total_budget - monthly_expenses, 2) if total_budget > 0 else None

        return {
            "available_balance": available_balance,
            "total_income": total_income,
            "total_expenses": total_expenses,
            "monthly_income": monthly_income,
            "monthly_expenses": monthly_expenses,
            "monthly_savings": monthly_savings,
            "total_monthly_budget": total_budget if total_budget > 0 else None,
            "remaining_budget": remaining_budget,
            "month_key": _month_key(ref),
            "formatted": {
                "available_balance": format_inr(available_balance),
                "total_income": format_inr(total_income),
                "total_expenses": format_inr(total_expenses),
                "monthly_income": format_inr(monthly_income),
                "monthly_expenses": format_inr(monthly_expenses),
                "monthly_savings": format_inr(monthly_savings),
                "remaining_budget": format_inr(remaining_budget) if remaining_budget is not None else None,
            },
        }

    # ------------------------------------------------------------------
    # Tool 4: Get Spending Summary
    # ------------------------------------------------------------------
    def get_spending_summary(
        self,
        user_id: str,
        period: str = "month",
        category: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        as_of: Optional[date] = None,
    ) -> Dict[str, Any]:
        ref = as_of or date.today()
        p = (period or "month").lower().strip()

        if p == "today":
            s_date, e_date = ref, ref
        elif p in ("week", "this_week"):
            s_date = ref - timedelta(days=ref.weekday())
            e_date = ref
        elif p in ("last_week",):
            this_mon = ref - timedelta(days=ref.weekday())
            s_date = this_mon - timedelta(days=7)
            e_date = this_mon - timedelta(days=1)
        elif p in ("last_month",):
            py, pm = _prev_month(ref.year, ref.month)
            s_date, e_date = _month_bounds(py, pm)
        elif p == "custom" and start_date and end_date:
            s_date, e_date = start_date, end_date
        else:
            p = "month"
            s_date, e_date = _month_bounds(ref.year, ref.month)

        txs = self.repo.list_transactions(
            user_id,
            start_date=s_date,
            end_date=e_date,
            category=category,
            tx_type="expense",
            limit=2000,
        )

        total_spent = round(sum(float(t["amount"]) for t in txs), 2)
        by_cat_map: Dict[str, float] = defaultdict(float)
        by_day_map: Dict[str, float] = defaultdict(float)
        for t in txs:
            by_cat_map[t["category"]] += float(t["amount"])
            by_day_map[str(t["date"])[:10]] += float(t["amount"])

        by_category = [
            {
                "category": cat,
                "amount": round(amt, 2),
                "percentage": round((amt / total_spent) * 100, 1) if total_spent > 0 else 0.0,
                "formatted": format_inr(amt),
            }
            for cat, amt in sorted(by_cat_map.items(), key=lambda x: x[1], reverse=True)
        ]

        daily_trend = [
            {"date": d, "amount": round(amt, 2)}
            for d, amt in sorted(by_day_map.items())
        ]

        return {
            "period": p,
            "start_date": s_date.isoformat(),
            "end_date": e_date.isoformat(),
            "category_filter": category,
            "total_spent": total_spent,
            "formatted_total": format_inr(total_spent),
            "transaction_count": len(txs),
            "by_category": by_category,
            "daily_trend": daily_trend,
            "top_transactions": txs[:5],
        }

    # ------------------------------------------------------------------
    # Tool 5: Analyse Spending (patterns, MoM, outliers, discretionary)
    # ------------------------------------------------------------------
    def analyse_spending(self, user_id: str, as_of: Optional[date] = None) -> Dict[str, Any]:
        ref = as_of or date.today()
        cur_start, cur_end = _month_bounds(ref.year, ref.month)
        py, pm = _prev_month(ref.year, ref.month)
        prev_start, prev_end = _month_bounds(py, pm)

        cur_tx = self.repo.list_transactions(user_id, start_date=cur_start, end_date=cur_end, limit=2000)
        prev_tx = self.repo.list_transactions(user_id, start_date=prev_start, end_date=prev_end, limit=2000)

        cur_expenses = [t for t in cur_tx if t["type"] == "expense"]
        prev_expenses = [t for t in prev_tx if t["type"] == "expense"]
        cur_income = round(sum(float(t["amount"]) for t in cur_tx if t["type"] == "income"), 2)
        prev_income = round(sum(float(t["amount"]) for t in prev_tx if t["type"] == "income"), 2)

        cur_total = round(sum(float(t["amount"]) for t in cur_expenses), 2)
        prev_total = round(sum(float(t["amount"]) for t in prev_expenses), 2)

        # Category totals for both months
        cur_cats: Dict[str, float] = defaultdict(float)
        prev_cats: Dict[str, float] = defaultdict(float)
        for t in cur_expenses:
            cur_cats[t["category"]] += float(t["amount"])
        for t in prev_expenses:
            prev_cats[t["category"]] += float(t["amount"])

        highest_categories = [
            {
                "category": cat,
                "amount": round(amt, 2),
                "share_pct": round((amt / cur_total) * 100, 1) if cur_total > 0 else 0.0,
                "formatted": format_inr(amt),
            }
            for cat, amt in sorted(cur_cats.items(), key=lambda x: x[1], reverse=True)[:5]
        ]

        # Month-over-Month comparison
        expense_diff = round(cur_total - prev_total, 2)
        expense_diff_pct = (
            round((expense_diff / prev_total) * 100, 1) if prev_total > 0 else None
        )
        all_cat_names = sorted(set(cur_cats.keys()) | set(prev_cats.keys()))
        category_comparison = []
        for cat in all_cat_names:
            c_amt = round(cur_cats.get(cat, 0.0), 2)
            p_amt = round(prev_cats.get(cat, 0.0), 2)
            diff = round(c_amt - p_amt, 2)
            pct = round((diff / p_amt) * 100, 1) if p_amt > 0 else None
            category_comparison.append(
                {
                    "category": cat,
                    "current_month": c_amt,
                    "last_month": p_amt,
                    "difference": diff,
                    "change_pct": pct,
                }
            )

        # Outlier detection across recent 90 days
        ninety_days_ago = ref - timedelta(days=90)
        hist_expenses = self.repo.list_transactions(
            user_id, start_date=ninety_days_ago, end_date=cur_end, tx_type="expense", limit=3000
        )
        amounts = [float(t["amount"]) for t in hist_expenses]
        outliers: List[Dict[str, Any]] = []
        if len(amounts) >= 4:
            mean_val = statistics.mean(amounts)
            stdev_val = statistics.stdev(amounts)
            threshold = max(mean_val + 2 * stdev_val, mean_val * 2.5)
            for t in cur_expenses:
                amt = float(t["amount"])
                if amt >= threshold and amt > 0:
                    outliers.append(
                        {
                            "id": t["id"],
                            "description": t["description"],
                            "category": t["category"],
                            "amount": amt,
                            "formatted": format_inr(amt),
                            "date": t["date"],
                            "reason": f"Significantly higher than your typical expense average ({format_inr(mean_val)}).",
                        }
                    )

        # Spending patterns (weekday vs weekend, payment methods, daily avg)
        weekend_sum = 0.0
        weekday_sum = 0.0
        payment_counts: Dict[str, int] = defaultdict(int)
        for t in cur_expenses:
            d = date.fromisoformat(str(t["date"])[:10])
            if d.weekday() >= 5:
                weekend_sum += float(t["amount"])
            else:
                weekday_sum += float(t["amount"])
            pm_label = t.get("payment_method") or "unspecified"
            payment_counts[pm_label] += 1

        days_elapsed = max(1, ref.day)
        avg_daily_spend = round(cur_total / days_elapsed, 2)

        # Unnecessary / discretionary expenses
        discretionary_items: List[Dict[str, Any]] = []
        discretionary_total = 0.0
        for t in cur_expenses:
            cat_l = t["category"].strip().lower()
            desc_l = t["description"].lower()
            is_non_essential_cat = cat_l in _DISCRETIONARY_CATEGORIES
            is_treat_food = cat_l == "food" and any(
                kw in desc_l
                for kw in ("swiggy", "zomato", "pizza", "burger", "cafe", "coffee", "ice cream", "biryani", "party", "snack")
            )
            if is_non_essential_cat or is_treat_food:
                amt = float(t["amount"])
                discretionary_total += amt
                discretionary_items.append(
                    {
                        "id": t["id"],
                        "description": t["description"],
                        "category": t["category"],
                        "amount": amt,
                        "formatted": format_inr(amt),
                        "date": t["date"],
                    }
                )

        return {
            "current_month": _month_key(ref),
            "last_month": f"{py:04d}-{pm:02d}",
            "current_month_expenses": cur_total,
            "last_month_expenses": prev_total,
            "current_month_income": cur_income,
            "last_month_income": prev_income,
            "month_over_month": {
                "expense_difference": expense_diff,
                "expense_change_pct": expense_diff_pct,
                "direction": "increased" if expense_diff > 0 else ("decreased" if expense_diff < 0 else "unchanged"),
                "by_category": category_comparison,
            },
            "highest_categories": highest_categories,
            "patterns": {
                "avg_daily_spend": avg_daily_spend,
                "weekday_total": round(weekday_sum, 2),
                "weekend_total": round(weekend_sum, 2),
                "payment_method_counts": dict(payment_counts),
            },
            "outliers": outliers[:5],
            "unnecessary_expenses": {
                "total": round(discretionary_total, 2),
                "formatted_total": format_inr(discretionary_total),
                "count": len(discretionary_items),
                "items": discretionary_items[:10],
            },
        }

    # ------------------------------------------------------------------
    # Tool 6: Budgets
    # ------------------------------------------------------------------
    def create_or_update_budget(self, user_id: str, payload: BudgetUpsert) -> Dict[str, Any]:
        month_key = payload.month_key or _month_key(date.today())
        cat_name, _, _ = self.resolve_category(user_id, "expense", payload.category, payload.category)
        saved = self.repo.upsert_budget(
            user_id,
            {
                "category": cat_name,
                "month_key": month_key,
                "amount_limit": round(float(payload.amount_limit), 2),
                "alert_threshold_pct": payload.alert_threshold_pct,
            },
        )
        statuses = self.get_budget_status(user_id, category=cat_name, month_key=month_key)
        return statuses[0] if statuses else saved

    def get_budget_status(
        self,
        user_id: str,
        category: Optional[str] = None,
        month_key: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        m_key = month_key or _month_key(date.today())
        year, month = map(int, m_key.split("-"))
        start_d, end_d = _month_bounds(year, month)

        budgets = self.repo.list_budgets(user_id, month_key=m_key, category=category)
        expenses = self.repo.list_transactions(
            user_id, start_date=start_d, end_date=end_d, tx_type="expense", limit=2000
        )

        spent_by_cat: Dict[str, float] = defaultdict(float)
        for t in expenses:
            spent_by_cat[t["category"].strip().lower()] += float(t["amount"])

        results: List[Dict[str, Any]] = []
        for b in budgets:
            cat = b["category"]
            limit_amt = float(b["amount_limit"])
            spent = round(spent_by_cat.get(cat.strip().lower(), 0.0), 2)
            remaining = round(limit_amt - spent, 2)
            pct = round((spent / limit_amt) * 100, 1) if limit_amt > 0 else 0.0
            threshold = int(b.get("alert_threshold_pct", 80))

            if pct >= 100:
                status = "exceeded"
                alert = f"You have exceeded your {cat} budget ({pct}% used, {format_inr(abs(remaining))} over)."
            elif pct >= threshold:
                status = "warning"
                alert = f"You have already used {pct}% of your {cat} budget. Try reducing {cat.lower()} expenses for the remaining days."
            else:
                status = "ok"
                alert = None

            results.append(
                {
                    "id": b["id"],
                    "category": cat,
                    "month_key": m_key,
                    "budget_limit": limit_amt,
                    "spent": spent,
                    "remaining": remaining,
                    "percent_used": pct,
                    "status": status,
                    "alert": alert,
                }
            )
        return results

    # ------------------------------------------------------------------
    # Tool 7: Money Survival Mode
    # ------------------------------------------------------------------
    def _compute_survival_metrics(
        self,
        balance: float,
        start_date: date,
        next_income_date: date,
        upcoming_expenses: List[Dict[str, Any]],
        essential_daily_expenses: float,
        emergency_reserve: float,
        as_of: Optional[date] = None,
    ) -> Dict[str, Any]:
        ref = as_of or date.today()
        remaining_days = max(1, (next_income_date - ref).days)
        upcoming_total = round(sum(float(item.get("amount", 0)) for item in upcoming_expenses), 2)
        spendable_pool = round(balance - upcoming_total - emergency_reserve, 2)
        daily_limit = round(spendable_pool / remaining_days, 2)
        weekly_limit = round(daily_limit * min(7, remaining_days), 2)

        required_essential_total = round(essential_daily_expenses * remaining_days, 2)
        shortage_warning = spendable_pool <= 0 or daily_limit < essential_daily_expenses
        shortage_amount = (
            round(max(0.0, required_essential_total - spendable_pool), 2)
            if shortage_warning
            else 0.0
        )

        return {
            "current_balance": round(balance, 2),
            "start_date": start_date,
            "next_income_date": next_income_date,
            "upcoming_expenses": upcoming_expenses,
            "upcoming_expenses_total": upcoming_total,
            "essential_daily_expenses": round(essential_daily_expenses, 2),
            "emergency_reserve": round(emergency_reserve, 2),
            "spendable_pool": spendable_pool,
            "remaining_days": remaining_days,
            "daily_limit": daily_limit,
            "weekly_limit": weekly_limit,
            "shortage_warning": shortage_warning,
            "shortage_amount": shortage_amount,
        }

    def survival_mode_calculate(
        self, user_id: str, req: SurvivalCalculateRequest, as_of: Optional[date] = None
    ) -> Dict[str, Any]:
        ref = as_of or date.today()
        upcoming_dicts = [
            {
                "title": item.title,
                "amount": round(float(item.amount), 2),
                "due_date": item.due_date.isoformat() if item.due_date else None,
            }
            for item in req.upcoming_expenses
        ]
        metrics = self._compute_survival_metrics(
            balance=float(req.balance),
            start_date=ref,
            next_income_date=req.next_income_date,
            upcoming_expenses=upcoming_dicts,
            essential_daily_expenses=float(req.essential_daily_expenses),
            emergency_reserve=float(req.emergency_reserve),
            as_of=ref,
        )
        saved = self.repo.save_survival_plan(
            user_id,
            {
                "initial_balance": round(float(req.balance), 2),
                **metrics,
            },
        )
        return {**saved, "upcoming_expenses_total": metrics["upcoming_expenses_total"], "spendable_pool": metrics["spendable_pool"]}

    def get_active_survival_plan(self, user_id: str, as_of: Optional[date] = None) -> Optional[Dict[str, Any]]:
        plan = self.repo.get_active_survival_plan(user_id)
        if not plan:
            return None
        return self._refresh_plan_dict(user_id, plan, balance_delta=0.0, as_of=as_of)

    def recalculate_active_survival_plan(
        self, user_id: str, balance_delta: float = 0.0, as_of: Optional[date] = None
    ) -> Optional[Dict[str, Any]]:
        plan = self.repo.get_active_survival_plan(user_id)
        if not plan:
            return None
        return self._refresh_plan_dict(user_id, plan, balance_delta=balance_delta, as_of=as_of)

    def _refresh_plan_dict(
        self,
        user_id: str,
        plan: Dict[str, Any],
        balance_delta: float = 0.0,
        as_of: Optional[date] = None,
    ) -> Dict[str, Any]:
        new_balance = round(float(plan["current_balance"]) + float(balance_delta), 2)
        next_inc = date.fromisoformat(str(plan["next_income_date"])[:10])
        start_d = date.fromisoformat(str(plan.get("start_date") or date.today())[:10])
        upcoming = plan.get("upcoming_expenses") or []
        metrics = self._compute_survival_metrics(
            balance=new_balance,
            start_date=start_d,
            next_income_date=next_inc,
            upcoming_expenses=upcoming,
            essential_daily_expenses=float(plan.get("essential_daily_expenses", 0)),
            emergency_reserve=float(plan.get("emergency_reserve", 0)),
            as_of=as_of,
        )
        updated = self.repo.update_survival_plan(
            user_id,
            plan["id"],
            {
                "current_balance": metrics["current_balance"],
                "remaining_days": metrics["remaining_days"],
                "daily_limit": metrics["daily_limit"],
                "weekly_limit": metrics["weekly_limit"],
                "shortage_warning": metrics["shortage_warning"],
                "shortage_amount": metrics["shortage_amount"],
            },
        )
        merged = updated or {**plan, **metrics}
        merged["upcoming_expenses_total"] = metrics["upcoming_expenses_total"]
        merged["spendable_pool"] = metrics["spendable_pool"]
        return merged

    # ------------------------------------------------------------------
    # Tool 8: Purchase Simulation (NEVER creates a transaction)
    # ------------------------------------------------------------------
    def simulate_purchase(
        self, user_id: str, req: SimulatePurchaseRequest, as_of: Optional[date] = None
    ) -> Dict[str, Any]:
        ref = as_of or date.today()
        price = round(float(req.price), 2)
        bal_info = self.get_balance(user_id, as_of=ref)
        survival = self.get_active_survival_plan(user_id, as_of=ref)

        # Prefer tracked balance; if user has zero transactions but an active survival plan balance, use survival balance
        current_balance = bal_info["available_balance"]
        if current_balance == 0 and survival and float(survival["current_balance"]) > 0:
            current_balance = float(survival["current_balance"])

        balance_after = round(current_balance - price, 2)
        remaining_monthly_budget = bal_info["remaining_budget"]

        cat_name, _, _ = self.resolve_category(user_id, "expense", req.category or "Shopping", req.item)
        cat_budgets = self.get_budget_status(user_id, category=cat_name, month_key=_month_key(ref))
        cat_budget_remaining = cat_budgets[0]["remaining"] if cat_budgets else None

        upcoming_total = float(survival["upcoming_expenses_total"]) if survival else 0.0
        emergency_reserve = float(survival["emergency_reserve"]) if survival else 0.0
        next_income_date = survival["next_income_date"] if survival else None
        essential_needed = (
            float(survival["essential_daily_expenses"]) * int(survival["remaining_days"])
            if survival
            else 0.0
        )

        goals = self.get_savings_goals(user_id, as_of=ref)
        active_goals_remaining = round(
            sum(g["remaining_amount"] for g in goals if g["status"] == "active"), 2
        )

        # Deterministic risk evaluation
        reasons: List[str] = []
        impact_level = "Safe"

        committed_floor = upcoming_total + emergency_reserve + essential_needed
        if balance_after < 0:
            impact_level = "Risky"
            reasons.append(
                f"Your balance would go negative ({format_inr(balance_after)}) after spending {format_inr(price)}."
            )
        elif survival and balance_after < committed_floor:
            impact_level = "Risky"
            reasons.append(
                f"This leaves {format_inr(balance_after)}, which is below the {format_inr(committed_floor)} needed for upcoming bills, essentials, and reserve."
            )
        elif cat_budget_remaining is not None and price > cat_budget_remaining * 1.25:
            impact_level = "Risky"
            reasons.append(
                f"It exceeds your remaining {cat_name} budget ({format_inr(cat_budget_remaining)}) by {format_inr(price - cat_budget_remaining)}."
            )
        elif (
            balance_after < max(500.0, current_balance * 0.25)
            or (remaining_monthly_budget is not None and price > remaining_monthly_budget)
            or (cat_budget_remaining is not None and price > cat_budget_remaining)
            or (active_goals_remaining > 0 and balance_after < active_goals_remaining * 0.25)
        ):
            impact_level = "Caution"
            if cat_budget_remaining is not None and price > cat_budget_remaining:
                reasons.append(
                    f"It exceeds your remaining {cat_name} budget ({format_inr(cat_budget_remaining)})."
                )
            elif remaining_monthly_budget is not None and price > remaining_monthly_budget:
                reasons.append(
                    f"It pushes you past your remaining monthly budget ({format_inr(remaining_monthly_budget)})."
                )
            else:
                reasons.append(
                    f"It uses a large share of your available balance, leaving {format_inr(balance_after)}."
                )
        else:
            reasons.append(
                f"You will still have {format_inr(balance_after)} left, keeping your budgets and commitments safe."
            )

        return {
            "item": req.item,
            "price": price,
            "category": cat_name,
            "current_balance": current_balance,
            "balance_after_purchase": balance_after,
            "remaining_monthly_budget": remaining_monthly_budget,
            "category_budget_remaining": cat_budget_remaining,
            "upcoming_expenses_total": upcoming_total,
            "active_savings_goals_remaining": active_goals_remaining,
            "next_income_date": next_income_date,
            "impact_level": impact_level,
            "reason": " ".join(reasons),
            "transaction_created": False,
        }

    # ------------------------------------------------------------------
    # Tool 9: Savings Suggestions
    # ------------------------------------------------------------------
    def savings_suggestions(
        self,
        user_id: str,
        target_amount: Optional[float] = None,
        period: str = "month",
        as_of: Optional[date] = None,
    ) -> Dict[str, Any]:
        ref = as_of or date.today()
        lookback_start = ref - timedelta(days=30)
        expenses = self.repo.list_transactions(
            user_id, start_date=lookback_start, end_date=ref, tx_type="expense", limit=2000
        )

        # Group discretionary & high-frequency categories
        cat_totals: Dict[str, float] = defaultdict(float)
        cat_counts: Dict[str, int] = defaultdict(int)
        for t in expenses:
            cat_totals[t["category"]] += float(t["amount"])
            cat_counts[t["category"]] += 1

        discretionary_pool = 0.0
        candidates: List[Dict[str, Any]] = []
        for cat, amt in sorted(cat_totals.items(), key=lambda x: x[1], reverse=True):
            cat_l = cat.lower()
            # Treat Shopping, Entertainment, Subscriptions, Food (restaurant/delivery) as trimmable
            trimmable_ratio = 0.4 if cat_l in _DISCRETIONARY_CATEGORIES else (0.25 if cat_l == "food" else 0.1)
            potential = round(amt * trimmable_ratio, 2)
            if potential >= 50:
                discretionary_pool += potential
                candidates.append(
                    {
                        "category": cat,
                        "recent_30d_spend": round(amt, 2),
                        "transactions": cat_counts[cat],
                        "suggested_cut_pct": int(trimmable_ratio * 100),
                        "potential_savings": potential,
                        "formatted_potential": format_inr(potential),
                    }
                )

        desired = round(float(target_amount), 2) if target_amount else round(discretionary_pool, 2)
        achievable = round(sum(c["potential_savings"] for c in candidates), 2)

        # Scale suggestions proportionally if user gave a specific target_amount
        suggestions: List[Dict[str, Any]] = []
        if desired > 0 and achievable > 0:
            scale = min(1.5, desired / achievable)
            running = 0.0
            for c in candidates[:4]:
                cut = round(min(c["recent_30d_spend"] * 0.6, c["potential_savings"] * scale), 2)
                running += cut
                suggestions.append(
                    {
                        "category": c["category"],
                        "current_spend": c["recent_30d_spend"],
                        "suggested_savings": cut,
                        "formatted_savings": format_inr(cut),
                        "tip": f"Reduce {c['category']} spending ({format_inr(c['recent_30d_spend'])} in last 30 days) by {format_inr(cut)}.",
                    }
                )
        else:
            running = 0.0

        return {
            "target_amount": desired if target_amount else None,
            "period": period,
            "estimated_achievable_savings": round(running, 2),
            "formatted_achievable": format_inr(running),
            "suggestions": suggestions,
            "disclaimer": "Informational guidance based on your recorded spending history, not professional financial advice.",
        }

    # ------------------------------------------------------------------
    # Tool 10: Savings Goals
    # ------------------------------------------------------------------
    def _enrich_goal(self, goal: Dict[str, Any], as_of: Optional[date] = None) -> Dict[str, Any]:
        ref = as_of or date.today()
        target = float(goal["target_amount"])
        saved = float(goal["saved_amount"])
        remaining = round(max(0.0, target - saved), 2)
        progress_pct = round(min(100.0, (saved / target) * 100), 1) if target > 0 else 0.0

        months_left = None
        req_monthly = None
        t_date = goal.get("target_date")
        if t_date:
            td = date.fromisoformat(str(t_date)[:10])
            days_left = max(1, (td - ref).days)
            months_left = max(1, math.ceil(days_left / 30))
            req_monthly = round(remaining / months_left, 2)

        return {
            **goal,
            "target_amount": target,
            "saved_amount": saved,
            "remaining_amount": remaining,
            "progress_pct": progress_pct,
            "months_left": months_left,
            "required_monthly_savings": req_monthly,
        }

    def create_savings_goal(self, user_id: str, payload: SavingsGoalCreate, as_of: Optional[date] = None) -> Dict[str, Any]:
        goal = self.repo.create_savings_goal(
            user_id,
            {
                "name": payload.name.strip(),
                "target_amount": round(float(payload.target_amount), 2),
                "saved_amount": round(float(payload.saved_amount), 2),
                "target_date": payload.target_date,
            },
        )
        return self._enrich_goal(goal, as_of=as_of)

    def get_savings_goals(self, user_id: str, as_of: Optional[date] = None) -> List[Dict[str, Any]]:
        goals = self.repo.list_savings_goals(user_id)
        return [self._enrich_goal(g, as_of=as_of) for g in goals]

    def add_to_savings_goal(
        self,
        user_id: str,
        goal_id_or_name: str,
        amount: float,
        as_of: Optional[date] = None,
    ) -> Optional[Dict[str, Any]]:
        goals = self.repo.list_savings_goals(user_id)
        target_goal = None
        key = goal_id_or_name.strip().lower()
        for g in goals:
            if g["id"] == goal_id_or_name or g["name"].strip().lower() == key or key in g["name"].strip().lower():
                target_goal = g
                break
        if not target_goal:
            return None
        updated = self.repo.contribute_savings_goal(user_id, target_goal["id"], round(float(amount), 2))
        if not updated:
            return None
        if updated.get("status") == "completed":
            self.repo.add_notification(
                user_id,
                {
                    "type": "savings_milestone",
                    "title": f"Goal completed: {updated['name']}",
                    "message": f"Congratulations! You reached {format_inr(updated['target_amount'])} for {updated['name']}.",
                },
            )
        return self._enrich_goal(updated, as_of=as_of)

    # ------------------------------------------------------------------
    # Tool 11: Recent & Search Transactions
    # ------------------------------------------------------------------
    def get_recent_transactions(
        self,
        user_id: str,
        limit: int = 10,
        category: Optional[str] = None,
        tx_type: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> List[Dict[str, Any]]:
        safe_limit = max(1, min(100, int(limit)))
        return self.repo.list_transactions(
            user_id,
            start_date=start_date,
            end_date=end_date,
            category=category,
            tx_type=tx_type,
            limit=safe_limit,
        )

    def search_transactions(
        self,
        user_id: str,
        query: str,
        category: Optional[str] = None,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        safe_limit = max(1, min(100, int(limit)))
        return self.repo.list_transactions(
            user_id,
            category=category,
            search=query,
            limit=safe_limit,
        )
