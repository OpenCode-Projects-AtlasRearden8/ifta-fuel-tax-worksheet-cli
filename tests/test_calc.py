from __future__ import annotations

import pytest

from ifta_worksheet.calc import RECEIPT_TOLERANCE_GALLONS, build_result, round_money
from ifta_worksheet.models import WorksheetRow


def test_allocates_miles_by_fleet_mpg_and_computes_tax() -> None:
    worksheet = [
        WorksheetRow("IN", 100.0, 5.0),
        WorksheetRow("IL", 200.0, 25.0),
    ]
    rates = {"IN": 0.30, "IL": 0.40}

    result = build_result(worksheet, rates, quarter="2026-Q4")

    assert result.ok
    assert result.total_miles == 300.0
    assert result.total_purchased_gallons == 30.0
    assert result.fleet_mpg == pytest.approx(10.0)

    in_row, il_row = result.rows
    assert in_row.taxable_gallons == pytest.approx(10.0)
    assert in_row.net_gallons == pytest.approx(5.0)
    assert in_row.tax_due == pytest.approx(1.50)

    assert il_row.taxable_gallons == pytest.approx(20.0)
    assert il_row.net_gallons == pytest.approx(-5.0)
    assert il_row.tax_due == pytest.approx(-2.00)

    assert result.total_tax_due == pytest.approx(-0.50)


def test_round_money_uses_half_up() -> None:
    assert round_money(0.425) == 0.43
    assert round_money(2.675) == 2.68
    assert round_money(-0.425) == -0.43


def test_receipt_tolerance_is_half_gallon() -> None:
    assert RECEIPT_TOLERANCE_GALLONS == 0.5


def test_missing_rate_is_fatal() -> None:
    result = build_result([WorksheetRow("IN", 100.0, 10.0)], {})

    assert not result.ok
    assert any("missing rate for IN" in error for error in result.errors)
    assert any("rate table has no data rows" in error for error in result.errors)
    assert result.rows == []
    assert result.fleet_mpg == 0.0
    assert result.total_tax_due == 0.0


def test_totals_use_rounded_row_amounts() -> None:
    worksheet = [
        WorksheetRow("IN", 100.0, 5.0),
        WorksheetRow("IL", 200.0, 25.0),
    ]
    result = build_result(worksheet, {"IN": 0.333, "IL": 0.111})

    assert [row.tax_due for row in result.rows] == [1.67, -0.56]
    assert result.total_tax_due == 1.11
