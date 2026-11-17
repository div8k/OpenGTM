"""Currency- and timezone-safe helpers.

Rules: amounts always carry a currency; amounts in different currencies are never
added; conversion needs an explicit, dated rate; dates are computed in the
business's timezone.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class CurrencyMismatch(ValueError):
    pass


def _dec(value) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


def normalize_currency(code: str) -> str:
    code = (code or "").strip().upper()
    if len(code) != 3 or not code.isalpha():
        raise ValueError(f"currency must be a 3-letter code, got {code!r}")
    return code


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str

    @staticmethod
    def of(amount, currency: str) -> "Money":
        return Money(_dec(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                     normalize_currency(currency))

    def _check(self, other: "Money") -> None:
        if self.currency != other.currency:
            raise CurrencyMismatch(
                f"cannot combine {self.currency} and {other.currency} without a stated rate")

    def __add__(self, other: "Money") -> "Money":
        self._check(other)
        return Money.of(self.amount + other.amount, self.currency)

    def __sub__(self, other: "Money") -> "Money":
        self._check(other)
        return Money.of(self.amount - other.amount, self.currency)

    def __gt__(self, other: "Money") -> bool:
        self._check(other)
        return self.amount > other.amount

    def as_dict(self) -> dict:
        return {"amount": float(self.amount), "currency": self.currency}


def convert(money: Money, to_currency: str, rate, rate_date: str) -> Tuple[Money, dict]:
    """Convert with an explicit rate (units of ``to_currency`` per 1 unit of the
    source currency) and its date. Returns the new amount and a conversion record
    that preserves the original."""
    to_currency = normalize_currency(to_currency)
    rate = _dec(rate)
    if rate <= 0:
        raise ValueError("rate must be positive")
    if not rate_date:
        raise ValueError("a conversion needs the date of the rate")
    date.fromisoformat(rate_date)
    converted = Money.of(money.amount * rate, to_currency)
    record = {"from": money.as_dict(), "to": converted.as_dict(),
              "rate": float(rate), "rate_date": rate_date}
    return converted, record


def tz(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"unknown timezone {name!r}") from exc


def local_date(moment: datetime, tz_name: str) -> date:
    """The calendar date of ``moment`` in the business's timezone."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(tz(tz_name)).date()


def end_of_local_day_utc(day: date, tz_name: str) -> datetime:
    """The UTC instant at which ``day`` ends in the business's timezone. Uses the
    start of the next local day so daylight-saving changes are handled."""
    nxt = datetime.combine(day + timedelta(days=1), time(0, 0), tzinfo=tz(tz_name))
    return nxt.astimezone(timezone.utc)


def is_overdue(due: date, now: datetime, tz_name: str) -> bool:
    return local_date(now, tz_name) > due


def days_until(due: date, now: datetime, tz_name: str) -> int:
    return (due - local_date(now, tz_name)).days


def week_bounds(now: datetime, tz_name: str) -> Tuple[date, date]:
    """Monday..Sunday of the local week containing ``now``."""
    today = local_date(now, tz_name)
    start = today - timedelta(days=today.weekday())
    return start, start + timedelta(days=6)


def parse_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    return date.fromisoformat(str(value).strip()[:10])
