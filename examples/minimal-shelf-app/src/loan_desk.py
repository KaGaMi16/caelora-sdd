"""Fictional Example: calculate a library return fee."""

from datetime import date

DAILY_FEE_CENTS = 25


def overdue_fee(due: date, returned: date) -> int:
    days = max(0, (returned - due).days)
    return days * DAILY_FEE_CENTS
