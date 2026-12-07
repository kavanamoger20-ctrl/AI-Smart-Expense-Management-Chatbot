"""Deterministic local NLP parser for SpendSense AI when Gemini API is unavailable/unconfigured."""

import re
from typing import Any, Dict, List, Optional, Tuple

from app.utils.currency import format_inr, parse_indian_amount

_AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr)?\s*([0-9][0-9,]*(?:\.[0-9]+)?(?:\s*(?:k|thousand|l|lac|lakh|lakhs|cr|crore|crores)\b)?)",
    re.IGNORECASE,
)

_INCOME_WORDS = (
    "salary",
    "received",
    "earned",
    "credited",
    "got paid",
    "freelance",
    "income",
    "refund",
    "cashback",
    "bonus",
    "pocket money",
    "stipend",
    "dividend",
)

_EXPENSE_WORDS = (
    "spent",
    "spend",
    "paid",
    "pay",
    "bought",
    "buy",
    "ordered",
    "order",
    "expense",
    "cost",
    "charged",
    "ate",
    "drank",
)

_CATEGORIES_LIST = [
    "Food",
    "Groceries",
    "Travel",
    "Shopping",
    "Bills",
    "Rent",
    "Health",
    "Education",
    "Entertainment",
    "Subscriptions",
    "Salary",
    "Freelance",
    "Investment",
    "Gift",
    "Refund",
    "Other",
]


def _extract_amounts(text: str) -> List[Tuple[str, float]]:
    results: List[Tuple[str, float]] = []
    for match in _AMOUNT_RE.finditer(text):
        raw = match.group(0).strip()
        num_part = match.group(1).strip()
        # Avoid matching bare years like 2026 in ISO dates (2026-12-07)
        start, end = match.span()
        before = text[max(0, start - 1):start]
        after = text[end:end + 1]
        if before == "-" or after == "-":
            continue
        # Avoid matching "15 days" as an amount of 15
        trailing = text[end:end + 12].lower()
        if re.match(r"^\s*(?:days?|months?|weeks?|years?|%)\b", trailing):
            continue
        try:
            val = parse_indian_amount(num_part)
            results.append((raw, val))
        except ValueError:
            continue
    return results


def _extract_payment_method(text: str) -> Optional[str]:
    low = text.lower()
    if re.search(r"\bupi\b|\bgpay\b|\bphonepe\b|\bpaytm\b", low):
        return "upi"
    if re.search(r"\bcash\b", low):
        return "cash"
    if re.search(r"\bcard\b|\bcredit\b|\bdebit\b", low):
        return "card"
    if re.search(r"\bbank\b|\bneft\b|\bimps\b|\brtgs\b|\btransfer\b", low):
        return "bank_transfer"
    return None


def _extract_date_phrase(text: str) -> Optional[str]:
    low = text.lower()
    iso = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", low)
    if iso:
        return iso.group(1)
    for phrase in ("day before yesterday", "yesterday", "today", "tomorrow"):
        if re.search(rf"\b{phrase}\b", low):
            return phrase
    last_wd = re.search(r"\blast\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", low)
    if last_wd:
        return last_wd.group(0)
    ago = re.search(r"\b\d+\s+days?\s+ago\b", low)
    if ago:
        return ago.group(0)
    return None


def _extract_category_hint(text: str) -> Optional[str]:
    low = text.lower()
    for cat in _CATEGORIES_LIST:
        if re.search(rf"\b{re.escape(cat.lower())}\b", low):
            return cat
    return None


def _clean_description(segment: str) -> str:
    cleaned = _AMOUNT_RE.sub(" ", segment)
    cleaned = re.sub(
        r"\b(i|spent|spend|paid|pay|bought|buy|received|earned|got|on|for|via|using|through|with|today|yesterday|tomorrow|rupees|rs|inr|from|my|the|a|an)\b",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"[()₹,]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .:-")
    return cleaned or "Expense"


def parse_local_intent(
    message: str,
    previous_user_message: Optional[str] = None,
    previous_bot_message: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Parse user message into a list of tool calls + a response hint.
    Returns: {"tool_calls": [(name, args), ...], "direct_reply": Optional[str]}
    """
    text = message.strip()
    low = text.lower()

    # 0. Clarification follow-up: if previous bot message asked a question and user replied concisely
    if previous_user_message and previous_bot_message and previous_bot_message.strip().endswith("?"):
        is_short_followup = len(text.split()) <= 5 and not any(
            w in low for w in ("balance", "budget", "analyse", "analyze", "afford", "simulate", "delete", "hi", "hello")
        )
        if is_short_followup:
            combined = f"{previous_user_message.strip()} {text}"
            return parse_local_intent(combined)

    # 1. Greetings
    if re.fullmatch(r"(hi|hello|hey|hii+|namaste|good morning|good evening|help|what can you do\??)", low):
        return {
            "tool_calls": [],
            "direct_reply": (
                "Hi! I'm SpendSense AI. Tell me expenses like 'I spent ₹250 on dinner', "
                "ask 'What is my balance?', 'Analyse my spending', 'Can I afford headphones worth ₹2,500?', "
                "or 'I have ₹3,000 left for the next 15 days'."
            ),
        }

    # 2. Confirm delete vs request delete
    if ("confirm" in low and "delete" in low) or re.fullmatch(r"(yes|confirm|yes delete|confirm delete)[.!]?", low):
        if "delete" in low or low in ("yes", "confirm"):
            return {"tool_calls": [("delete_transaction", {"transaction_id": "last", "confirmed": True})], "direct_reply": None}

    if re.search(r"\b(delete|undo|remove)\b.*\b(last|recent|latest|transaction|expense)\b", low):
        return {"tool_calls": [("delete_transaction", {"transaction_id": "last", "confirmed": False})], "direct_reply": None}

    # 3. Follow-up updates: amount ("make it ₹200") or category ("change that to Travel")
    amt_update = re.search(
        r"\b(?:make|update|change|set)\s+(?:it|that|the\s+amount|the\s+last(?:\s+(?:expense|transaction))?|last)\s+(?:to|as)?\s*(?:₹|rs\.?|inr)?\s*([0-9][0-9,]*(?:\.[0-9]+)?(?:\s*(?:k|thousand|l|lac|lakh|lakhs|cr|crore|crores)\b)?)",
        low,
    )
    if amt_update and "budget" not in low:
        return {
            "tool_calls": [("update_transaction", {"transaction_id": "last", "amount": amt_update.group(1).strip()})],
            "direct_reply": None,
        }

    cat_change = re.search(
        r"\b(?:change|move|mark|recategorize|set)\s+(?:the\s+)?(?:category|that|it)\s+(?:to|as)\s+([a-zA-Z ]+)",
        low,
    )
    if cat_change:
        target_cat = cat_change.group(1).strip().title()
        return {"tool_calls": [("change_category", {"transaction_id": "last", "new_category": target_cat})], "direct_reply": None}

    # 4. Purchase Simulation (MUST NOT create transaction)
    if any(kw in low for kw in ("can i afford", "simulate", "want to buy", "should i buy", "afford ")):
        amounts = _extract_amounts(text)
        if not amounts:
            return {
                "tool_calls": [("request_clarification", {"question": "What is the price of the item you want to simulate?", "missing_field": "price"})],
                "direct_reply": None,
            }
        price = amounts[-1][1]
        item_match = re.search(r"(?:afford|buy|simulate)\s+(?:a|an|the)?\s*([a-zA-Z0-9 _-]+?)(?:\s+(?:worth|for|costing|at|of|in|₹|rs|\d)|\?|$)", text, re.IGNORECASE)
        item_name = item_match.group(1).strip() if item_match and item_match.group(1).strip() else "Purchase item"
        cat_hint = _extract_category_hint(text) or "Shopping"
        return {
            "tool_calls": [("simulate_purchase", {"item": item_name, "price": str(price), "category": cat_hint})],
            "direct_reply": None,
        }

    # 5. Money Survival Mode
    if any(kw in low for kw in ("survival", "survive", "left for the next", "manage it", "next income", "days left")):
        amounts = _extract_amounts(text)
        days_match = re.search(r"(?:next|for)\s+(\d+)\s+days?", low)
        iso_match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", low)
        if not amounts:
            return {
                "tool_calls": [("request_clarification", {"question": "How much balance do you have available right now for Money Survival Mode?", "missing_field": "balance"})],
                "direct_reply": None,
            }
        if not days_match and not iso_match:
            return {
                "tool_calls": [("request_clarification", {"question": "When is your next income date (e.g., 'in 15 days' or YYYY-MM-DD)?", "missing_field": "next_income_date"})],
                "direct_reply": None,
            }
        balance_val = amounts[0][1]
        next_date_str = iso_match.group(1) if iso_match else f"in {days_match.group(1)} days"

        upcoming_list = []
        up_match = re.search(r"upcoming\s+(?:expenses|bills)(?:\s+total)?[:\s]+(?:₹|rs\.?)?\s*([0-9,]+(?:\.[0-9]+)?)", low)
        if up_match:
            upcoming_list.append({"title": "Upcoming bills", "amount": up_match.group(1).replace(",", "")})

        ess_match = re.search(r"essential\s+daily(?:\s+expenses)?[:\s]+(?:₹|rs\.?)?\s*([0-9,]+(?:\.[0-9]+)?)", low)
        res_match = re.search(r"(?:emergency\s+)?reserve[:\s]+(?:₹|rs\.?)?\s*([0-9,]+(?:\.[0-9]+)?)", low)

        return {
            "tool_calls": [
                (
                    "survival_mode_calculate",
                    {
                        "balance": str(balance_val),
                        "next_income_date": next_date_str,
                        "upcoming_expenses": upcoming_list,
                        "essential_daily_expenses": ess_match.group(1).replace(",", "") if ess_match else "0",
                        "emergency_reserve": res_match.group(1).replace(",", "") if res_match else "0",
                    },
                )
            ],
            "direct_reply": None,
        }

    # 6. Budgets (set vs status)
    set_budget = re.search(r"(?:set|create|update)\s+(?:a\s+)?([a-zA-Z]+)\s+budget\s+(?:to|at|of)?\s*(?:₹|rs\.?)?\s*([0-9,]+(?:\.[0-9]+)?[kKlL]?)", low)
    if set_budget:
        return {
            "tool_calls": [
                ("create_or_update_budget", {"category": set_budget.group(1).title(), "amount_limit": set_budget.group(2)})
            ],
            "direct_reply": None,
        }
    if "budget" in low and not any(w in low for w in ("balance", "summary", "income")):
        cat_hint = _extract_category_hint(text)
        return {"tool_calls": [("get_budget_status", {"category": cat_hint} if cat_hint else {})], "direct_reply": None}

    # 7. Savings goals & suggestions
    goal_contrib = re.search(
        r"\b(?:add|contribute|put)\s+(?:₹|rs\.?|inr)?\s*([0-9][0-9,]*(?:\.[0-9]+)?(?:\s*(?:k|thousand|l|lac|lakh|lakhs)\b)?)\s+(?:to|toward|towards)\s+(?:my\s+)?(.+?)(?:\s+goal)?$",
        low,
    )
    if goal_contrib and ("goal" in low or "fund" in low or "saving" in low):
        return {
            "tool_calls": [
                (
                    "add_to_savings_goal",
                    {
                        "goal_name_or_id": goal_contrib.group(2).strip(),
                        "amount": goal_contrib.group(1).strip(),
                    },
                )
            ],
            "direct_reply": None,
        }

    if "savings goal" in low or "my goals" in low or "show goals" in low:
        amounts = _extract_amounts(text)
        if any(w in low for w in ("create", "add goal", "new goal", "set goal")) and amounts:
            name_m = re.search(r"(?:goal\s+(?:for|called|named)?\s*)([a-zA-Z0-9 ]+?)(?:\s+(?:of|target|worth|₹|\d)|$)", text, re.IGNORECASE)
            gname = name_m.group(1).strip() if name_m and name_m.group(1).strip() else "Savings Goal"
            return {
                "tool_calls": [("create_savings_goal", {"name": gname, "target_amount": str(amounts[0][1])})],
                "direct_reply": None,
            }
        return {"tool_calls": [("get_savings_goals", {})], "direct_reply": None}

    if any(kw in low for kw in ("how can i save", "save ", "savings suggestion", "reduce spending")):
        amounts = _extract_amounts(text)
        args: Dict[str, Any] = {}
        if amounts:
            args["target_amount"] = str(amounts[0][1])
        return {"tool_calls": [("savings_suggestions", args)], "direct_reply": None}

    # 8. Balance & overview
    if any(kw in low for kw in ("balance", "how much left", "how much money do i have", "account overview")):
        return {"tool_calls": [("get_balance", {})], "direct_reply": None}

    # 9. Spending analysis (MoM, highest categories, unnecessary, outliers)
    if any(kw in low for kw in ("analyse", "analyze", "compare", "last month", "most", "highest", "unnecessary", "discretionary", "outlier", "insight", "pattern")):
        if "compare" in low or "analyse" in low or "analyze" in low or "most" in low or "unnecessary" in low or "insight" in low or "outlier" in low:
            return {"tool_calls": [("analyse_spending", {})], "direct_reply": None}

    # 10. Spending summary
    if any(kw in low for kw in ("how much did i spend", "how much have i spent", "spending summary", "total spent", "spent today", "spent this", "spent last")):
        period = "month"
        if "today" in low:
            period = "today"
        elif "this week" in low or "week" in low:
            period = "week"
        elif "last month" in low:
            period = "last_month"
        cat_hint = _extract_category_hint(text)
        args = {"period": period}
        if cat_hint:
            args["category"] = cat_hint
        return {"tool_calls": [("get_spending_summary", args)], "direct_reply": None}

    # 11. Search or Recent transactions
    if "search " in low:
        q = text.split(" ", 1)[1].strip() if " " in text else text
        return {"tool_calls": [("search_transactions", {"query": q})], "direct_reply": None}
    if any(kw in low for kw in ("recent transaction", "show transaction", "list transaction", "last transaction")):
        return {"tool_calls": [("get_recent_transactions", {"limit": 10})], "direct_reply": None}

    # 12. Record transaction(s) — split multi-item phrases like "₹100 tea and ₹300 auto"
    segments = re.split(r"\s+(?:and|&)\s+|,", text)
    tx_calls: List[Tuple[str, Dict[str, Any]]] = []
    global_pm = _extract_payment_method(text)
    global_date = _extract_date_phrase(text)
    global_is_income = any(re.search(rf"\b{re.escape(w)}\b", low) for w in _INCOME_WORDS)

    for seg in segments:
        seg_clean = seg.strip()
        if not seg_clean:
            continue
        amounts = _extract_amounts(seg_clean)
        if not amounts:
            continue
        seg_low = seg_clean.lower()
        is_inc = global_is_income or any(re.search(rf"\b{re.escape(w)}\b", seg_low) for w in _INCOME_WORDS)
        tx_type = "income" if is_inc else "expense"
        cat_hint = _extract_category_hint(seg_clean)
        desc = _clean_description(seg_clean)
        pm = _extract_payment_method(seg_clean) or global_pm
        dt = _extract_date_phrase(seg_clean) or global_date
        args: Dict[str, Any] = {
            "type": tx_type,
            "amount": str(amounts[0][1]),
            "description": desc,
        }
        if cat_hint:
            args["category"] = cat_hint
        if dt:
            args["date"] = dt
        if pm:
            args["payment_method"] = pm
        tx_calls.append(("add_transaction", args))

    if tx_calls:
        return {"tool_calls": tx_calls, "direct_reply": None}

    # Expense/income phrasing without an amount -> ask clarification
    if any(re.search(rf"\b{re.escape(w)}\b", low) for w in _EXPENSE_WORDS + _INCOME_WORDS):
        return {
            "tool_calls": [
                ("request_clarification", {"question": "How much was the amount for this transaction?", "missing_field": "amount"})
            ],
            "direct_reply": None,
        }

    return {
        "tool_calls": [],
        "direct_reply": (
            "I help with personal finance tracking, budgets, Money Survival Mode, purchase simulations, and savings. "
            "Try saying: 'I spent ₹250 on dinner', 'What is my balance?', or 'Can I afford headphones worth ₹2,500?'."
        ),
    }


def format_local_reply(tool_results: List[Tuple[str, Dict[str, Any]]]) -> str:
    """Build a crisp, accurate reply strictly from executed tool outputs."""
    parts: List[str] = []
    for name, res in tool_results:
        if "error" in res:
            parts.append(res["error"])
            continue
        if name == "add_transaction":
            tx = res["transaction"]
            verb = "income" if tx["type"] == "income" else "expense"
            line = f"Recorded {format_inr(tx['amount'])} {verb} under {tx['category']} ({tx['description']})."
            if res.get("budget_alert"):
                line += f" {res['budget_alert']}"
            parts.append(line)
        elif name == "update_transaction":
            tx = res["transaction"]
            parts.append(f"Updated transaction to {format_inr(tx['amount'])} ({tx['category']} — {tx['description']}).")
        elif name == "change_category":
            tx = res["transaction"]
            parts.append(f"Changed category for {tx['description']} to {tx['category']}.")
        elif name == "delete_transaction":
            tx = res["transaction"]
            if res.get("needs_confirmation"):
                parts.append(f"Please confirm deleting {tx['description']} ({format_inr(tx['amount'])}) on {tx['date']}.")
            else:
                parts.append(f"Deleted {tx['description']} ({format_inr(tx['amount'])}).")
        elif name == "get_balance":
            parts.append(
                f"Your available balance is {format_inr(res['available_balance'])}. "
                f"This month: {format_inr(res['monthly_income'])} income, {format_inr(res['monthly_expenses'])} expenses."
            )
        elif name == "get_spending_summary":
            parts.append(
                f"You spent {format_inr(res['total_spent'])} across {res['transaction_count']} transaction(s) ({res['period']})."
            )
        elif name == "analyse_spending":
            mom = res["month_over_month"]
            top = res["highest_categories"][0]["category"] if res.get("highest_categories") else "N/A"
            parts.append(
                f"This month you spent {format_inr(res['current_month_expenses'])} vs {format_inr(res['last_month_expenses'])} last month "
                f"({mom['direction']}). Top category: {top}. "
                "Informational guidance based on your data, not professional financial advice."
            )
        elif name in ("get_budget_status", "create_or_update_budget"):
            if name == "create_or_update_budget":
                parts.append(
                    f"Saved {res['category']} budget at {format_inr(res['budget_limit'])} ({res['percent_used']}% used)."
                )
            else:
                cnt = len(res.get("budgets") or [])
                parts.append(f"Here is your budget status across {cnt} category budget(s)." if cnt else "No budgets are set for this month yet.")
        elif name == "survival_mode_calculate":
            parts.append(
                f"Money Survival Mode active: your safe daily limit is {format_inr(res['daily_limit'])}/day "
                f"({format_inr(res['weekly_limit'])}/week) for {res['remaining_days']} remaining days."
            )
        elif name == "simulate_purchase":
            parts.append(
                f"{res['item']} ({format_inr(res['price'])}) is {res['impact_level']}. {res['reason']} "
                "Informational guidance based on your data, not professional financial advice."
            )
        elif name == "savings_suggestions":
            parts.append(
                f"Estimated achievable savings: {format_inr(res['estimated_achievable_savings'])}. "
                "Informational guidance based on your data, not professional financial advice."
            )
        elif name == "create_savings_goal":
            parts.append(f"Created savings goal '{res['name']}' with target {format_inr(res['target_amount'])}.")
        elif name == "get_savings_goals":
            cnt = len(res.get("goals") or [])
            parts.append(f"You have {cnt} savings goal(s)." if cnt else "You don't have any savings goals yet.")
        elif name == "add_to_savings_goal":
            parts.append(f"Updated '{res['name']}' to {format_inr(res['saved_amount'])} / {format_inr(res['target_amount'])} ({res['progress_pct']}%).")
        elif name in ("get_recent_transactions", "search_transactions"):
            cnt = len(res.get("transactions") or [])
            parts.append(f"Found {cnt} matching transaction(s).")
        elif name == "request_clarification":
            parts.append(res.get("question", "Could you clarify?"))

    return " ".join(parts).strip() or "Done!"
