"""REST API endpoints for transactions, analytics, budgets, survival mode, simulation, and savings."""

from datetime import date
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import AuthenticatedUser, verify_supabase_jwt
from app.dependencies import get_finance_service
from app.schemas import (
    BudgetUpsert,
    SavingsGoalContribute,
    SavingsGoalCreate,
    SimulatePurchaseRequest,
    SurvivalCalculateRequest,
    TransactionCreate,
    TransactionUpdate,
)
from app.services.finance_service import FinanceService

router = APIRouter(prefix="/api", tags=["finance"])


@router.get("/categories")
def list_categories(
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> List[Dict[str, Any]]:
    return svc.repo.list_categories(user.user_id)


@router.get("/balance")
def get_balance(
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    return svc.get_balance(user.user_id)


@router.get("/transactions")
def list_transactions(
    limit: int = Query(default=50, ge=1, le=200),
    category: Optional[str] = Query(default=None),
    type: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> List[Dict[str, Any]]:
    return svc.repo.list_transactions(
        user.user_id,
        start_date=start_date,
        end_date=end_date,
        category=category,
        tx_type=type,
        search=search,
        limit=limit,
    )


@router.post("/transactions", status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionCreate,
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    return svc.add_transaction(user.user_id, payload)


@router.patch("/transactions/{transaction_id}")
def update_transaction(
    transaction_id: str,
    payload: TransactionUpdate,
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    updated = svc.update_transaction(user.user_id, transaction_id, payload)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Transaction not found."},
        )
    return updated


@router.delete("/transactions/{transaction_id}")
def delete_transaction(
    transaction_id: str,
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    res = svc.delete_transaction(user.user_id, transaction_id, confirmed=True)
    if not res["found"]:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Transaction not found."},
        )
    return {"deleted": True, "transaction": res["transaction"]}


@router.get("/analytics/summary")
def spending_summary(
    period: str = Query(default="month"),
    category: Optional[str] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    return svc.get_spending_summary(
        user.user_id,
        period=period,
        category=category,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/analytics/insights")
def spending_analysis(
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    return svc.analyse_spending(user.user_id)


@router.get("/budgets")
def list_budgets(
    category: Optional[str] = Query(default=None),
    month_key: Optional[str] = Query(default=None),
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> List[Dict[str, Any]]:
    return svc.get_budget_status(user.user_id, category=category, month_key=month_key)


@router.post("/budgets")
def upsert_budget(
    payload: BudgetUpsert,
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    return svc.create_or_update_budget(user.user_id, payload)


@router.delete("/budgets/{budget_id}")
def delete_budget(
    budget_id: str,
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    ok = svc.repo.delete_budget(user.user_id, budget_id)
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Budget not found."},
        )
    return {"deleted": True}


@router.get("/survival")
def get_active_survival(
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    plan = svc.get_active_survival_plan(user.user_id)
    return {"plan": plan}


@router.post("/survival/calculate")
def calculate_survival(
    payload: SurvivalCalculateRequest,
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    return svc.survival_mode_calculate(user.user_id, payload)


@router.post("/simulate-purchase")
def simulate_purchase(
    payload: SimulatePurchaseRequest,
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    return svc.simulate_purchase(user.user_id, payload)


@router.get("/savings/suggestions")
def get_savings_suggestions(
    target_amount: Optional[float] = Query(default=None, gt=0),
    period: str = Query(default="month"),
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    return svc.savings_suggestions(user.user_id, target_amount=target_amount, period=period)


@router.get("/savings/goals")
def list_savings_goals(
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> List[Dict[str, Any]]:
    return svc.get_savings_goals(user.user_id)


@router.post("/savings/goals", status_code=status.HTTP_201_CREATED)
def create_savings_goal(
    payload: SavingsGoalCreate,
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    return svc.create_savings_goal(user.user_id, payload)


@router.post("/savings/goals/{goal_id}/contribute")
def contribute_savings_goal(
    goal_id: str,
    payload: SavingsGoalContribute,
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    updated = svc.add_to_savings_goal(user.user_id, goal_id, payload.amount)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Savings goal not found."},
        )
    return updated


@router.delete("/savings/goals/{goal_id}")
def delete_savings_goal(
    goal_id: str,
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    ok = svc.repo.delete_savings_goal(user.user_id, goal_id)
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Savings goal not found."},
        )
    return {"deleted": True}


@router.get("/notifications")
def list_notifications(
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> List[Dict[str, Any]]:
    return svc.repo.list_notifications(user.user_id)


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    ok = svc.repo.mark_notification_read(user.user_id, notification_id)
    return {"ok": ok}
