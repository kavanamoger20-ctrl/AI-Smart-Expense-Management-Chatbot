"""Unit tests for deterministic finance calculations, idempotency, and user isolation."""

from datetime import date, timedelta
import pytest

from app.db.memory_store import InMemoryStore
from app.schemas import (
    BudgetUpsert,
    SavingsGoalCreate,
    SimulatePurchaseRequest,
    SurvivalCalculateRequest,
    TransactionCreate,
    TransactionUpdate,
    UpcomingExpenseItem,
)
from app.services.finance_service import FinanceService
from app.utils.currency import format_inr, parse_indian_amount, parse_relative_date


def test_indian_formatting_and_parsing():
    assert format_inr(150000) == "₹1,50,000"
    assert format_inr(250) == "₹250"
    assert format_inr(-3200) == "-₹3,200"
    assert parse_indian_amount("₹1,50,000") == 150000.0
    assert parse_indian_amount("1.5k") == 1500.0
    assert parse_indian_amount("2 lakh") == 200000.0
    assert parse_indian_amount("Rs 250") == 250.0


def test_relative_date_parsing():
    ref = date(2026, 12, 6)  # Sunday
    assert parse_relative_date("today", ref) == ref
    assert parse_relative_date("yesterday", ref) == date(2026, 12, 5)
    assert parse_relative_date("last Friday", ref) == date(2026, 12, 4)
    assert parse_relative_date("in 15 days", ref) == date(2026, 12, 21)


def test_transaction_autocat_and_idempotency():
    svc = FinanceService(InMemoryStore())
    user_a = "user-a"

    res1 = svc.add_transaction(
        user_a,
        TransactionCreate(type="expense", amount=250, category="Food", description="dinner", source="chatbot"),
        client_message_id="msg-1",
    )
    res2 = svc.add_transaction(
        user_a,
        TransactionCreate(type="expense", amount=250, category="Food", description="dinner", source="chatbot"),
        client_message_id="msg-1",
    )
    assert res1["deduplicated"] is False
    assert res2["deduplicated"] is True
    assert res1["transaction"]["id"] == res2["transaction"]["id"]
    assert res1["transaction"]["category"] == "Food"
    assert len(svc.get_recent_transactions(user_a, limit=10)) == 1


def test_balance_and_budget_alerts():
    svc = FinanceService(InMemoryStore())
    uid = "user-1"
    today = date.today()

    svc.add_transaction(uid, TransactionCreate(type="income", amount=50000, category="Salary", description="Dec salary", date=today))
    svc.create_or_update_budget(uid, BudgetUpsert(category="Food", amount_limit=2000))
    res = svc.add_transaction(uid, TransactionCreate(type="expense", amount=1700, category="Food", description="team lunch", date=today))

    assert res["budget_alert"] is not None
    assert "85.0%" in res["budget_alert"]

    bal = svc.get_balance(uid, as_of=today)
    assert bal["total_income"] == 50000.0
    assert bal["total_expenses"] == 1700.0
    assert bal["available_balance"] == 48300.0
    assert bal["monthly_savings"] == 48300.0
    assert bal["remaining_budget"] == 300.0


def test_survival_mode_and_recalculation():
    svc = FinanceService(InMemoryStore())
    uid = "user-surv"
    ref = date.today()

    plan = svc.survival_mode_calculate(
        uid,
        SurvivalCalculateRequest(
            balance=3000,
            next_income_date=ref + timedelta(days=15),
            upcoming_expenses=[],
            essential_daily_expenses=150,
            emergency_reserve=0,
        ),
        as_of=ref,
    )
    assert plan["remaining_days"] == 15
    assert plan["daily_limit"] == 200.0
    assert plan["weekly_limit"] == 1400.0
    assert plan["shortage_warning"] is False

    # Recording a ₹300 expense automatically recalculates survival plan
    res = svc.add_transaction(
        uid,
        TransactionCreate(type="expense", amount=300, category="Food", description="groceries", date=ref),
    )
    updated_plan = res["survival_plan"]
    assert updated_plan["current_balance"] == 2700.0
    assert updated_plan["daily_limit"] == 180.0

    # With upcoming expense & emergency reserve
    plan2 = svc.survival_mode_calculate(
        uid,
        SurvivalCalculateRequest(
            balance=5000,
            next_income_date=ref + timedelta(days=10),
            upcoming_expenses=[UpcomingExpenseItem(title="WiFi bill", amount=1000)],
            essential_daily_expenses=400,
            emergency_reserve=1000,
        ),
        as_of=ref,
    )
    # spendable = 5000 - 1000 - 1000 = 3000 => 300/day < 400 essential => shortage warning!
    assert plan2["spendable_pool"] == 3000.0
    assert plan2["daily_limit"] == 300.0
    assert plan2["shortage_warning"] is True
    assert plan2["shortage_amount"] == 1000.0


def test_simulate_purchase_never_creates_transaction():
    svc = FinanceService(InMemoryStore())
    uid = "user-sim"
    today = date.today()
    svc.add_transaction(uid, TransactionCreate(type="income", amount=5000, category="Salary", description="stipend", date=today))
    svc.create_or_update_budget(uid, BudgetUpsert(category="Shopping", amount_limit=1500))

    sim = svc.simulate_purchase(uid, SimulatePurchaseRequest(item="headphones", price=2500, category="Shopping"), as_of=today)
    assert sim["transaction_created"] is False
    assert sim["current_balance"] == 5000.0
    assert sim["balance_after_purchase"] == 2500.0
    assert sim["impact_level"] == "Risky"  # exceeds ₹1,500 Shopping budget by > 1.25x
    assert len(svc.get_recent_transactions(uid, limit=20)) == 1  # only the initial income tx


def test_month_over_month_and_savings_goals():
    svc = FinanceService(InMemoryStore())
    uid = "user-mom"
    ref = date(2026, 12, 15)
    # Last month (Nov 2026)
    svc.add_transaction(uid, TransactionCreate(type="expense", amount=1000, category="Food", description="nov food", date=date(2026, 11, 10)))
    # Current month (Dec 2026)
    svc.add_transaction(uid, TransactionCreate(type="expense", amount=1500, category="Food", description="swiggy pizza", date=date(2026, 12, 5)))
    svc.add_transaction(uid, TransactionCreate(type="expense", amount=500, category="Entertainment", description="movie", date=date(2026, 12, 6)))

    analysis = svc.analyse_spending(uid, as_of=ref)
    assert analysis["current_month_expenses"] == 2000.0
    assert analysis["last_month_expenses"] == 1000.0
    assert analysis["month_over_month"]["expense_difference"] == 1000.0
    assert analysis["month_over_month"]["expense_change_pct"] == 100.0
    assert analysis["unnecessary_expenses"]["total"] == 2000.0

    goal = svc.create_savings_goal(
        uid,
        SavingsGoalCreate(name="Emergency Fund", target_amount=12000, saved_amount=2000, target_date=ref + timedelta(days=150)),
        as_of=ref,
    )
    assert goal["remaining_amount"] == 10000.0
    assert goal["months_left"] == 5
    assert goal["required_monthly_savings"] == 2000.0


def test_user_isolation():
    svc = FinanceService(InMemoryStore())
    svc.add_transaction("user-a", TransactionCreate(type="expense", amount=500, category="Food", description="User A secret"))
    assert len(svc.get_recent_transactions("user-b", limit=20)) == 0
    tx_a = svc.get_recent_transactions("user-a", limit=1)[0]
    assert svc.update_transaction("user-b", tx_a["id"], TransactionUpdate(category="Travel")) is None
    assert svc.delete_transaction("user-b", tx_a["id"], confirmed=True)["deleted"] is False
