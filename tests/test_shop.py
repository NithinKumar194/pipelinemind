"""Tests for the demo ShopFlow service (these are what CI runs on every PR)."""
from decimal import Decimal

import pytest

from sample_service.config import load_config
from sample_service.orders import LineItem, order_total
from sample_service.pricing import apply_discount, to_money


def test_total_with_discount():
    items = [LineItem("TSHIRT", Decimal("24.99"), 1)]
    assert order_total(items, discount_percent=Decimal("20")) == Decimal("19.99")


def test_half_cent_rounds_up():
    assert to_money(Decimal("0.125")) == Decimal("0.13")


def test_total_with_tax_and_several_items():
    items = [LineItem("MUG", Decimal("7.50"), 2), LineItem("CAP", Decimal("12.25"), 1)]
    assert order_total(items, tax_percent=Decimal("18")) == Decimal("32.16")


def test_bad_discount_rejected():
    with pytest.raises(ValueError):
        apply_discount(Decimal("10"), Decimal("120"))


def test_missing_config_is_clear():
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        load_config(env={})
