"""Indian Rupee formatting, natural-language amount parsing, and relative date parsing."""

from datetime import date, timedelta
import re
from typing import Optional


def format_inr(amount: float | int, include_decimals: bool = False) -> str:
    """Format a number in Indian numbering style with ₹ symbol (e.g. ₹1,50,000)."""
    value = float(amount)
    negative = value < 0
    value = abs(value)

    if include_decimals and round(value, 2) % 1 != 0:
        formatted_num = f"{value:.2f}"
        integer_part, decimal_part = formatted_num.split(".")
    else:
        integer_part = str(int(round(value)))
        decimal_part = None

    if len(integer_part) > 3:
        last_three = integer_part[-3:]
        rest = integer_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        grouped = ",".join(reversed(groups)) + "," + last_three
    else:
        grouped = integer_part

    prefix = "-₹" if negative else "₹"
    if decimal_part is not None:
        return f"{prefix}{grouped}.{decimal_part}"
    return f"{prefix}{grouped}"


def parse_indian_amount(raw: str | float | int) -> float:
    """Parse amounts such as '₹1,50,000', 'Rs 250', '1.5k', '2 lakh', '1.2 cr'."""
    if isinstance(raw, (int, float)):
        val = float(raw)
        if val <= 0:
            raise ValueError("Amount must be greater than zero.")
        return round(val, 2)

    text = str(raw).strip().lower()
    text = text.replace("₹", "").replace("rs.", "").replace("rs", "").replace("inr", "").replace("rupees", "")
    text = text.replace(",", "").strip()

    match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s*(k|thousand|l|lac|lakh|lakhs|cr|crore|crores)?", text)
    if not match:
        raise ValueError(f"Could not parse valid positive amount from '{raw}'.")

    number = float(match.group(1))
    unit = match.group(2)
    multiplier = 1.0
    if unit in ("k", "thousand"):
        multiplier = 1_000.0
    elif unit in ("l", "lac", "lakh", "lakhs"):
        multiplier = 100_000.0
    elif unit in ("cr", "crore", "crores"):
        multiplier = 10_000_000.0

    val = round(number * multiplier, 2)
    if val <= 0 or val > 100_000_000:
        raise ValueError("Amount must be between ₹0.01 and ₹10,00,00,000.")
    return val


_WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}


def parse_relative_date(raw: Optional[str], reference_date: Optional[date] = None) -> date:
    """Parse ISO dates or relative phrases ('today', 'yesterday', 'last Friday', 'in 15 days')."""
    ref = reference_date or date.today()
    if not raw or not str(raw).strip():
        return ref

    text = str(raw).strip().lower()
    if text in ("today", "now"):
        return ref
    if text == "yesterday":
        return ref - timedelta(days=1)
    if text == "day before yesterday":
        return ref - timedelta(days=2)
    if text == "tomorrow":
        return ref + timedelta(days=1)

    in_days = re.fullmatch(r"(?:in|after|next)\s+(\d+)\s+days?", text)
    if in_days:
        return ref + timedelta(days=int(in_days.group(1)))

    ago_days = re.fullmatch(r"(\d+)\s+days?\s+ago", text)
    if ago_days:
        return ref - timedelta(days=int(ago_days.group(1)))

    last_wd = re.fullmatch(r"last\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)", text)
    if last_wd:
        target = _WEEKDAYS[last_wd.group(1)]
        delta = (ref.weekday() - target) % 7
        if delta == 0:
            delta = 7
        return ref - timedelta(days=delta)

    next_wd = re.fullmatch(r"next\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)", text)
    if next_wd:
        target = _WEEKDAYS[next_wd.group(1)]
        delta = (target - ref.weekday()) % 7
        if delta == 0:
            delta = 7
        return ref + timedelta(days=delta)

    try:
        return date.fromisoformat(text[:10])
    except ValueError as exc:
        raise ValueError(f"Invalid date format '{raw}'. Expected YYYY-MM-DD or relative date.") from exc
