"""Chatbot endpoints (/api/chat and /api/chat/history)."""

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, Query

from app.auth import AuthenticatedUser, verify_supabase_jwt
from app.config import Settings, get_settings
from app.dependencies import enforce_chat_rate_limit, get_finance_service
from app.schemas import ChatRequest, ChatResponse
from app.services.chatbot_service import ChatbotService
from app.services.finance_service import FinanceService

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def send_chat_message(
    payload: ChatRequest,
    user: AuthenticatedUser = Depends(enforce_chat_rate_limit),
    svc: FinanceService = Depends(get_finance_service),
    settings: Settings = Depends(get_settings),
) -> ChatResponse:
    bot = ChatbotService(finance=svc, settings=settings)
    return await bot.handle_message(
        user_id=user.user_id,
        message=payload.message,
        client_message_id=payload.client_message_id,
    )


@router.get("/history")
def get_chat_history(
    limit: int = Query(default=50, ge=1, le=200),
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> List[Dict[str, Any]]:
    return svc.repo.list_chat_history(user.user_id, limit=limit)


@router.delete("/history")
def clear_chat_history(
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    svc: FinanceService = Depends(get_finance_service),
) -> Dict[str, Any]:
    deleted_count = svc.repo.clear_chat_history(user.user_id)
    return {"cleared": True, "deleted_count": deleted_count}
