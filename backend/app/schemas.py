"""Pydantic schemas for SpendSense AI REST APIs and Chatbot payloads."""

from datetime import date as DateType, datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


TransactionType = Literal["income", "expense"]
PaymentMethod = Literal["upi", "cash", "card", "bank_transfer", "other"]
ImpactLevel = Literal["Safe", "Caution", "Risky"]


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Optional[Any] = None


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------

class TransactionCreate(BaseModel):
    type: TransactionType
    amount: float = Field(..., gt=0, le=100_000_000)
    category: str = Field(..., min_length=1, max_length=60)
    description: str = Field(default="", max_length=250)
    date: Optional[DateType] = None
    payment_method: Optional[PaymentMethod] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=128)
    source: Literal["manual", "chatbot", "recurring"] = "manual"

    @field_validator("category", "description", mode="before")
    @classmethod
    def strip_strings(cls, v: Any) -> str:
        return str(v).strip() if v is not None else ""


class TransactionUpdate(BaseModel):
    type: Optional[TransactionType] = None
    amount: Optional[float] = Field(default=None, gt=0, le=100_000_000)
    category: Optional[str] = Field(default=None, min_length=1, max_length=60)
    description: Optional[str] = Field(default=None, max_length=250)
    date: Optional[DateType] = None
    payment_method: Optional[PaymentMethod] = None


class TransactionOut(BaseModel):
    id: str
    user_id: str
    type: TransactionType
    amount: float
    category_id: Optional[str] = None
    category: str
    description: str
    date: DateType
    payment_method: Optional[str] = None
    source: str = "manual"
    created_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------

class CategoryOut(BaseModel):
    id: str
    user_id: Optional[str] = None
    name: str
    type: TransactionType
    icon: str = "tag"
    color: str = "#10B981"
    is_essential: bool = False
    is_default: bool = False


# ---------------------------------------------------------------------------
# Budgets
# ---------------------------------------------------------------------------

class BudgetUpsert(BaseModel):
    category: str = Field(..., min_length=1, max_length=60)
    amount_limit: float = Field(..., gt=0, le=100_000_000)
    month_key: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")
    alert_threshold_pct: int = Field(default=80, ge=1, le=100)


class BudgetStatusItem(BaseModel):
    id: Optional[str] = None
    category: str
    month_key: str
    budget_limit: float
    spent: float
    remaining: float
    percent_used: float
    status: Literal["ok", "warning", "exceeded"]
    alert: Optional[str] = None


# ---------------------------------------------------------------------------
# Survival Mode
# ---------------------------------------------------------------------------

class UpcomingExpenseItem(BaseModel):
    title: str = Field(..., min_length=1, max_length=100)
    amount: float = Field(..., gt=0, le=100_000_000)
    due_date: Optional[DateType] = None


class SurvivalCalculateRequest(BaseModel):
    balance: float = Field(..., ge=0, le=100_000_000)
    next_income_date: DateType
    upcoming_expenses: List[UpcomingExpenseItem] = Field(default_factory=list)
    essential_daily_expenses: float = Field(default=0, ge=0, le=10_000_000)
    emergency_reserve: float = Field(default=0, ge=0, le=100_000_000)


class SurvivalPlanOut(BaseModel):
    id: Optional[str] = None
    user_id: str
    initial_balance: float
    current_balance: float
    start_date: DateType
    next_income_date: DateType
    upcoming_expenses: List[Dict[str, Any]] = Field(default_factory=list)
    upcoming_expenses_total: float = 0.0
    essential_daily_expenses: float = 0.0
    emergency_reserve: float = 0.0
    spendable_pool: float = 0.0
    remaining_days: int
    daily_limit: float
    weekly_limit: float
    shortage_warning: bool = False
    shortage_amount: float = 0.0
    is_active: bool = True
    updated_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Purchase Simulation
# ---------------------------------------------------------------------------

class SimulatePurchaseRequest(BaseModel):
    item: str = Field(..., min_length=1, max_length=120)
    price: float = Field(..., gt=0, le=100_000_000)
    category: Optional[str] = Field(default="Shopping", max_length=60)


class SimulatePurchaseOut(BaseModel):
    item: str
    price: float
    current_balance: float
    balance_after_purchase: float
    remaining_monthly_budget: Optional[float] = None
    category_budget_remaining: Optional[float] = None
    upcoming_expenses_total: float = 0.0
    active_savings_goals_remaining: float = 0.0
    next_income_date: Optional[DateType] = None
    impact_level: ImpactLevel
    reason: str
    transaction_created: bool = False


# ---------------------------------------------------------------------------
# Savings Goals
# ---------------------------------------------------------------------------

class SavingsGoalCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    target_amount: float = Field(..., gt=0, le=100_000_000)
    saved_amount: float = Field(default=0, ge=0, le=100_000_000)
    target_date: Optional[DateType] = None


class SavingsGoalContribute(BaseModel):
    amount: float = Field(..., gt=0, le=100_000_000)


class SavingsGoalOut(BaseModel):
    id: str
    user_id: str
    name: str
    target_amount: float
    saved_amount: float
    remaining_amount: float
    progress_pct: float
    target_date: Optional[DateType] = None
    months_left: Optional[int] = None
    required_monthly_savings: Optional[float] = None
    status: str = "active"


# ---------------------------------------------------------------------------
# Chatbot
# ---------------------------------------------------------------------------

class ChatCard(BaseModel):
    type: Literal[
        "transaction_confirmation",
        "transaction_updated",
        "transaction_deleted",
        "delete_confirmation_required",
        "balance",
        "spending_summary",
        "spending_analysis",
        "budget_status",
        "survival_mode",
        "purchase_simulation",
        "savings_suggestions",
        "savings_goal",
        "transactions_list",
    ]
    title: str
    data: Dict[str, Any] = Field(default_factory=dict)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    client_message_id: Optional[str] = Field(default=None, max_length=128)

    @field_validator("message")
    @classmethod
    def sanitize_message(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty.")
        return cleaned


class ChatResponse(BaseModel):
    reply_text: str
    cards: List[ChatCard] = Field(default_factory=list)
    action_taken: Optional[str] = None
    needs_clarification: bool = False
    user_message_id: Optional[str] = None
    assistant_message_id: Optional[str] = None


class ChatHistoryItem(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    cards: List[Dict[str, Any]] = Field(default_factory=list)
    tool_calls: List[Dict[str, Any]] = Field(default_factory=list)
    created_at: Optional[datetime] = None


class NotificationOut(BaseModel):
    id: str
    type: str
    title: str
    message: str
    is_read: bool
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Local Authentication
# ---------------------------------------------------------------------------

class SignUpRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(default="", max_length=120)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1]:
            raise ValueError("Please enter a valid email address.")
        return cleaned

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()


class SignInRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class AuthUserOut(BaseModel):
    id: str
    email: str
    full_name: str = ""
    currency: str = "INR"


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: AuthUserOut

