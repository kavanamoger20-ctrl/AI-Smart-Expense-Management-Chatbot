"""Integration tests for /api/chat, JWT auth, Gemini tool-calling, idempotency, and fallbacks."""

from datetime import date, timedelta
from types import SimpleNamespace
from typing import Any, Dict, List

from fastapi.testclient import TestClient
import jwt
import pytest

from app.config import Settings, get_settings
from app.db.memory_store import InMemoryStore
from app.dependencies import chat_rate_limiter, get_repository
from app.main import app
from app.services.chatbot_service import ChatbotService
from app.services.finance_service import FinanceService

TEST_JWT_SECRET = "test-super-secret-jwt-key-at-least-32-chars"


def make_jwt(user_id: str, email: str = "user@example.com") -> str:
    return jwt.encode(
        {"sub": user_id, "email": email, "aud": "authenticated"},
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


class FakeGeminiClient:
    """Deterministic fake Gemini client returning scripted tool-calls / replies."""

    def __init__(self, steps: List[Any], fail: bool = False) -> None:
        self.steps = list(steps)
        self.fail = fail
        self.calls = 0

    def is_configured(self) -> bool:
        return True

    async def generate_step(self, contents, system_instruction, tools):
        if self.fail:
            raise RuntimeError("Simulated Gemini outage")
        idx = min(self.calls, len(self.steps) - 1)
        self.calls += 1
        return self.steps[idx]


def _fc(name: str, args: Dict[str, Any]):
    return SimpleNamespace(name=name, args=args)


def _resp(function_calls=None, text=""):
    return SimpleNamespace(function_calls=function_calls or [], text=text, candidates=[])


@pytest.fixture
def test_env():
    store = InMemoryStore()
    settings = Settings(
        supabase_jwt_secret=TEST_JWT_SECRET,
        gemini_api_key="fake-key",
        gemini_model="gemini-2.5-flash",
        chat_rate_limit_per_minute=5,
    )
    chat_rate_limiter._hits.clear()
    app.dependency_overrides[get_repository] = lambda: store
    app.dependency_overrides[get_settings] = lambda: settings
    client = TestClient(app)
    yield client, store, settings
    app.dependency_overrides.clear()


def test_auth_required_and_user_isolation(test_env):
    client, store, _ = test_env
    # Missing token -> 401
    r = client.get("/api/balance")
    assert r.status_code == 401

    token_a = make_jwt("user-a")
    token_b = make_jwt("user-b")

    # User A creates a transaction
    r_create = client.post(
        "/api/transactions",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"type": "expense", "amount": 450, "category": "Food", "description": "biryani"},
    )
    assert r_create.status_code == 201
    tx_id = r_create.json()["transaction"]["id"]

    # User B cannot see or delete User A's transaction
    r_list_b = client.get("/api/transactions", headers={"Authorization": f"Bearer {token_b}"})
    assert r_list_b.status_code == 200
    assert r_list_b.json() == []

    r_del_b = client.delete(f"/api/transactions/{tx_id}", headers={"Authorization": f"Bearer {token_b}"})
    assert r_del_b.status_code == 404


@pytest.mark.asyncio
async def test_chatbot_add_expense_and_idempotency():
    store = InMemoryStore()
    finance = FinanceService(store)
    settings = Settings(gemini_api_key="fake", gemini_model="gemini-2.5-flash")
    fake_gemini = FakeGeminiClient(
        steps=[
            _resp(function_calls=[_fc("add_transaction", {"type": "expense", "amount": "250", "category": "Food", "description": "dinner"})]),
            _resp(text="Recorded ₹250 under Food for dinner."),
        ]
    )
    bot = ChatbotService(finance=finance, settings=settings, gemini_client=fake_gemini)

    res1 = await bot.handle_message("user-a", "I spent ₹250 on dinner", client_message_id="cid-100")
    assert res1.cards[0].type == "transaction_confirmation"
    assert res1.cards[0].data["amount"] == 250.0
    assert res1.cards[0].data["category"] == "Food"
    assert "₹250" in res1.reply_text

    # Double send / retry with same client_message_id -> deduplicated, 1 tx in DB
    res2 = await bot.handle_message("user-a", "I spent ₹250 on dinner", client_message_id="cid-100")
    assert res2.action_taken == "deduplicated"
    assert len(finance.get_recent_transactions("user-a", limit=10)) == 1


@pytest.mark.asyncio
async def test_chatbot_missing_amount_asks_clarification():
    store = InMemoryStore()
    finance = FinanceService(store)
    settings = Settings(gemini_api_key="fake", gemini_model="gemini-2.5-flash")
    fake_gemini = FakeGeminiClient(
        steps=[
            _resp(function_calls=[_fc("request_clarification", {"question": "How much did you spend on lunch?", "missing_field": "amount"})]),
        ]
    )
    bot = ChatbotService(finance=finance, settings=settings, gemini_client=fake_gemini)
    res = await bot.handle_message("user-a", "I spent on lunch", client_message_id="cid-clarify")
    assert res.needs_clarification is True
    assert "how much" in res.reply_text.lower()
    assert len(finance.get_recent_transactions("user-a", limit=10)) == 0


@pytest.mark.asyncio
async def test_chatbot_multi_expense_and_simulate_purchase():
    store = InMemoryStore()
    finance = FinanceService(store)
    settings = Settings(gemini_api_key="fake", gemini_model="gemini-2.5-flash")
    fake_gemini = FakeGeminiClient(
        steps=[
            _resp(
                function_calls=[
                    _fc("add_transaction", {"type": "expense", "amount": "100", "category": "Food", "description": "tea"}),
                    _fc("add_transaction", {"type": "expense", "amount": "300", "category": "Travel", "description": "auto"}),
                ]
            ),
            _resp(text="Added ₹100 for tea (Food) and ₹300 for auto (Travel)."),
        ]
    )
    bot = ChatbotService(finance=finance, settings=settings, gemini_client=fake_gemini)
    res = await bot.handle_message("user-a", "₹100 tea and ₹300 auto", client_message_id="cid-multi")
    assert len(res.cards) == 2
    assert len(finance.get_recent_transactions("user-a", limit=10)) == 2

    # Purchase simulation must NOT create any transaction
    sim_gemini = FakeGeminiClient(
        steps=[
            _resp(function_calls=[_fc("simulate_purchase", {"item": "headphones", "price": "2500", "category": "Shopping"})]),
            _resp(text="Buying headphones worth ₹2,500 is Risky because your balance would drop below ₹0."),
        ]
    )
    bot_sim = ChatbotService(finance=finance, settings=settings, gemini_client=sim_gemini)
    sim_res = await bot_sim.handle_message("user-a", "I want to buy headphones worth ₹2,500", client_message_id="cid-sim")
    assert sim_res.cards[0].type == "purchase_simulation"
    assert sim_res.cards[0].data["transaction_created"] is False
    assert len(finance.get_recent_transactions("user-a", limit=10)) == 2


@pytest.mark.asyncio
async def test_chatbot_survival_mode_and_gemini_outage():
    store = InMemoryStore()
    finance = FinanceService(store)
    settings = Settings(gemini_api_key="fake", gemini_model="gemini-2.5-flash")
    fake_gemini = FakeGeminiClient(
        steps=[
            _resp(function_calls=[_fc("survival_mode_calculate", {"balance": "3000", "next_income_date": "in 15 days"})]),
            _resp(text="With ₹3,000 for 15 days, your daily survival limit is ₹200/day."),
        ]
    )
    bot = ChatbotService(finance=finance, settings=settings, gemini_client=fake_gemini)
    res = await bot.handle_message("user-a", "₹3,000 for 15 days", client_message_id="cid-surv")
    assert res.cards[0].type == "survival_mode"
    assert res.cards[0].data["daily_limit"] == 200.0
    assert finance.get_active_survival_plan("user-a") is not None

    # Gemini outage -> graceful fallback, no DB corruption
    outage_bot = ChatbotService(finance=finance, settings=settings, gemini_client=FakeGeminiClient([], fail=True))
    err_res = await outage_bot.handle_message("user-a", "I spent ₹500 on taxi", client_message_id="cid-fail")
    assert "trouble reaching" in err_res.reply_text.lower()
    assert err_res.cards == []
    assert len(finance.get_recent_transactions("user-a", limit=10)) == 0


def test_chat_rate_limiting_and_history_endpoints(test_env):
    client, store, _ = test_env
    token = make_jwt("user-rate")

    # Configure no gemini key -> hits graceful unconfigured message without external call
    app.dependency_overrides[get_settings] = lambda: Settings(
        supabase_jwt_secret=TEST_JWT_SECRET,
        gemini_api_key="",
        chat_rate_limit_per_minute=2,
    )

    r1 = client.post("/api/chat", headers={"Authorization": f"Bearer {token}"}, json={"message": "hi"})
    r2 = client.post("/api/chat", headers={"Authorization": f"Bearer {token}"}, json={"message": "hello"})
    r3 = client.post("/api/chat", headers={"Authorization": f"Bearer {token}"}, json={"message": "again"})
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r3.status_code == 429

    hist = client.get("/api/chat/history", headers={"Authorization": f"Bearer {token}"})
    assert hist.status_code == 200
    del_hist = client.delete("/api/chat/history", headers={"Authorization": f"Bearer {token}"})
    assert del_hist.status_code == 200
