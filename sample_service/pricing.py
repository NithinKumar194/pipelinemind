"""Money maths. Rule: money is Decimal, rounded HALF_UP to 0.01 (never float)."""
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def to_money(value) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def apply_discount(amount: Decimal, percent: Decimal) -> Decimal:
    """Price after a percentage discount, e.g. apply_discount(Decimal('24.99'), Decimal('20'))."""
    if not Decimal("0") <= percent <= Decimal("100"):
        raise ValueError("discount percent must be between 0 and 100")
    return to_money(amount * (Decimal("100") - percent) / Decimal("100"))


def add_tax(amount: Decimal, rate_percent: Decimal) -> Decimal:
    return to_money(amount * (Decimal("100") + rate_percent) / Decimal("100"))
