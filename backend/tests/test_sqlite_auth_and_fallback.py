"""Tests for SqliteStore persistence, local auth endpoints, and local chat fallback."""

from datetime import date, timedelta
from fastapi.testclient import TestClient
import pytest

from app.config import Settings, get_settings
from app.db.sqlite_store import SqliteStore
from app.dependencies import chat_rate_limiter, get_repository
from app.main import app
from app.services.chatbot_service import ChatbotService
from app.services.finance_service import FinanceService


@pytest.fixture
def sqlite_env(tmp_path):
    db_file = tmp_path / "test_spendsense.db"
    store = SqliteStore(str(db_file))
    settings = Settings(
        database_mode="sqlite",
        sqlite_db_path=str(db_file),
        local_jwt_secret="test-local-jwt-secret-key-at-least-32-chars",
        gemini_api_key="",
        chat_rate_limit_per_minute=20,
    )
    chat_rate_limiter._hits.clear()
    app.dependency_overrides[get_repository] = lambda: store
    app.dependency_overrides[get_settings] = lambda: settings
    client = TestClient(app)
    yield client, store, settings
    app.dependency_overrides.clear()


def test_local_auth_signup_signin_and_full_flow(sqlite_env):
    client, _store, _settings = sqlite_env

    mode_res = client.get("/api/auth/mode")
    assert mode_res.status_code == 200
    assert mode_res.json()["auth_mode"] == "local"
    assert mode_res.json()["db_mode"] == "sqlite"

    # Signup
    r_up = client.post(
        "/api/auth/signup",
        json={"email": "Aarav@Example.com", "password": "secret123", "full_name": "Aarav Sharma"},
    )
    assert r_up.status_code == 201
    up_data = r_up.json()
    assert up_data["user"]["email"] == "aarav@example.com"
    assert up_data["user"]["full_name"] == "Aarav Sharma"
    token = up_data["access_token"]

    # Duplicate email -> 409
    r_dup = client.post(
        "/api/auth/signup",
        json={"email": "aarav@example.com", "password": "secret123", "full_name": "Aarav"},
    )
    assert r_dup.status_code == 409

    # Wrong password -> 401
    r_bad = client.post(
        "/api/auth/signin",
        json={"email": "aarav@example.com", "password": "wrongpassword"},
    )
    assert r_bad.status_code == 401

    # Valid signin
    r_in = client.post(
        "/api/auth/signin",
        json={"email": "aarav@example.com", "password": "secret123"},
    )
    assert r_in.status_code == 200
    token = r_in.json()["access_token"]

    headers = {"Authorization": f"Bearer {token}"}
    r_me = client.get("/api/auth/me", headers=headers)
    assert r_me.status_code == 200
    assert r_me.json()["email"] == "aarav@example.com"

    # Categories seeded in SQLite
    r_cats = client.get("/api/categories", headers=headers)
    assert r_cats.status_code == 200
    assert any(c["name"] == "Food" for c in r_cats.json())

    # Chat fallback records transaction and persists history in SQLite
    r_chat = client.post(
        "/api/chat",
        headers=headers,
        json={"message": "I spent ₹250 on dinner via upi today", "client_message_id": "cid-1"},
    )
    assert r_chat.status_code == 200
    chat_json = r_chat.json()
    assert chat_json["cards"][0]["type"] == "transaction_confirmation"
    assert chat_json["cards"][0]["data"]["amount"] == 250.0

    # Balance reflects recorded transaction
    r_bal = client.get("/api/balance", headers=headers)
    assert r_bal.status_code == 200
    assert r_bal.json()["total_expenses"] == 250.0


def test_sqlite_store_crud_and_user_isolation(tmp_path):
    store = SqliteStore(str(tmp_path / "crud.db"))
    svc = FinanceService(store)
    u1 = store.create_user("u1@example.com", "hash1", "User One")["id"]
    u2 = store.create_user("u2@example.com", "hash2", "User Two")["id"]

    # Budget + transaction
    svc.create_or_update_budget(u1, {"category": "Food", "amount_limit": 1000} if False else __import__("app.schemas", fromlist=["BudgetUpsert"]).BudgetUpsert(category="Food", amount_limit=1000))
    from app.schemas import SavingsGoalCreate, SurvivalCalculateRequest, TransactionCreate

    svc.add_transaction(u1, TransactionCreate(type="income", amount=10000, category="Salary", description="Pay"))
    svc.add_transaction(u1, TransactionCreate(type="expense", amount=850, category="Food", description="Dinner"))

    assert svc.get_balance(u1)["available_balance"] == 9150.0
    assert svc.get_balance(u2)["available_balance"] == 0.0

    goal = svc.create_savings_goal(u1, SavingsGoalCreate(name="Laptop", target_amount=50000, saved_amount=10000))
    updated_goal = svc.add_to_savings_goal(u1, goal["id"], 5000)
    assert updated_goal["saved_amount"] == 15000.0

    plan = svc.survival_mode_calculate(
        u1,
        SurvivalCalculateRequest(balance=3000, next_income_date=date.today() + timedelta(days=15)),
    )
    assert plan["daily_limit"] == 200.0


@pytest.mark.asyncio
async def test_local_chat_fallback_intents(tmp_path):
    store = SqliteStore(str(tmp_path / "chat.db"))
    uid = store.create_user("chat@example.com", "hash", "Chat User")["id"]
    finance = FinanceService(store)
    bot = ChatbotService(finance=finance, settings=Settings(gemini_api_key="your-gemini-api-key"))

    # Missing amount -> clarification
    r_clarify = await bot.handle_message(uid, "I spent on lunch", client_message_id="c1")
    assert r_clarify.needs_clarification is True

    # Multi-item expense
    r_multi = await bot.handle_message(uid, "₹100 tea and ₹300 auto", client_message_id="c2")
    assert len(r_multi.cards) == 2
    assert len(finance.get_recent_transactions(uid, limit=10)) == 2

    # Survival mode
    r_surv = await bot.handle_message(uid, "I have ₹3,000 left for the next 15 days", client_message_id="c3")
    assert r_surv.cards[0].type == "survival_mode"
    assert r_surv.cards[0].data["daily_limit"] == 200.0

    # Purchase simulation never creates a transaction
    r_sim = await bot.handle_message(uid, "Can I afford headphones worth ₹2,500?", client_message_id="c4")
    assert r_sim.cards[0].type == "purchase_simulation"
    assert r_sim.cards[0].data["transaction_created"] is False
    assert len(finance.get_recent_transactions(uid, limit=10)) == 2

    # Follow-up "make it ₹200" updates last transaction & syncs chat card
    r_upd = await bot.handle_message(uid, "make it ₹200", client_message_id="c5")
    assert r_upd.cards[0].type == "transaction_updated"
    assert r_upd.cards[0].data["amount"] == 200.0
    latest_tx = finance.get_recent_transactions(uid, limit=1)[0]
    assert latest_tx["amount"] == 200.0

    # Follow-up "change that to Food"
    r_cat = await bot.handle_message(uid, "change that to Food", client_message_id="c6")
    assert r_cat.cards[0].data["category"] == "Food"

    # Clarification follow-up: missing amount followed by "₹180"
    r_ask = await bot.handle_message(uid, "I spent on lunch", client_message_id="c7")
    assert r_ask.needs_clarification is True
    r_ans = await bot.handle_message(uid, "₹180", client_message_id="c8")
    assert r_ans.cards[0].type == "transaction_confirmation"
    assert r_ans.cards[0].data["amount"] == 180.0
    assert r_ans.cards[0].data["category"] == "Food"

    # Undo / delete syncs chat_history card to transaction_deleted
    tx_to_del = r_ans.cards[0].data["id"]
    finance.delete_transaction(uid, tx_to_del, confirmed=True)
    history = store.list_chat_history(uid, limit=20)
    synced_cards = [c for m in history for c in m.get("cards", []) if c.get("data", {}).get("id") == tx_to_del]
    assert any(c["type"] == "transaction_deleted" for c in synced_cards)
