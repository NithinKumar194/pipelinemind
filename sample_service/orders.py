"""Order totals."""
from dataclasses import dataclass
from decimal import Decimal

from .pricing import add_tax, apply_discount, to_money


@dataclass
class LineItem:
    sku: str
    unit_price: Decimal
    quantity: int


def order_total(items: list[LineItem], discount_percent: Decimal = Decimal("0"),
                tax_percent: Decimal = Decimal("0")) -> Decimal:
    if any(i.quantity <= 0 for i in items):
        raise ValueError("quantity must be positive")
    subtotal = to_money(sum((i.unit_price * i.quantity for i in items), Decimal("0")))
    return add_tax(apply_discount(subtotal, discount_percent), tax_percent)
