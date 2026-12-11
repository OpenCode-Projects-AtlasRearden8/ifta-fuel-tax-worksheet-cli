from __future__ import annotations

from ifta_worksheet.calc import build_result
from ifta_worksheet.models import WorksheetRow


def test_receipt_gap_outside_tolerance_is_flagged() -> None:
    result = build_result(
        [WorksheetRow("IN", 100.0, 10.0)],
        {"IN": 0.30},
        {"IN": 8.0},
        quarter="2026-Q4",
    )

    assert result.ok
    row = result.rows[0]
    assert row.receipt_gallons == 8.0
    assert row.receipt_gap == 2.0
    assert "receipt gap +2.000 gal" in row.flags
    assert "IN: receipt gap +2.000 gal" in result.warnings


def test_small_receipt_gap_inside_tolerance_is_not_flagged() -> None:
    result = build_result(
        [WorksheetRow("IN", 100.0, 10.0)],
        {"IN": 0.30},
        {"IN": 9.6},
    )

    assert result.ok
    assert result.rows[0].flags == ()
    assert result.warnings == []


def test_receipt_for_unknown_jurisdiction_is_fatal() -> None:
    result = build_result(
        [WorksheetRow("IN", 100.0, 10.0)],
        {"IN": 0.30},
        {"OH": 5.0},
    )

    assert not result.ok
    assert "receipt jurisdiction OH has no matching worksheet row" in result.errors
    assert result.rows == []


def test_missing_itemized_receipts_is_flagged() -> None:
    result = build_result(
        [WorksheetRow("IN", 100.0, 10.0)],
        {"IN": 0.30},
        {},
    )

    assert result.ok
    row = result.rows[0]
    assert row.receipt_gallons is None
    assert row.receipt_gap is None
    assert "no itemized receipts" in row.flags
    assert "IN: no itemized receipts" in result.warnings


def test_no_fuel_purchased_in_jurisdiction_is_flagged() -> None:
    result = build_result(
        [
            WorksheetRow("IN", 100.0, 0.0),
            WorksheetRow("IL", 100.0, 20.0),
        ],
        {"IN": 0.30, "IL": 0.40},
    )

    assert result.ok
    assert "no fuel purchased here" in result.rows[0].flags
    assert "IN: no fuel purchased here" in result.warnings


def test_fuel_purchased_without_miles_is_flagged() -> None:
    result = build_result(
        [
            WorksheetRow("IN", 0.0, 10.0),
            WorksheetRow("IL", 100.0, 10.0),
        ],
        {"IN": 0.30, "IL": 0.40},
    )

    assert result.ok
    assert "fuel purchased with no miles" in result.rows[0].flags
    assert "IN: fuel purchased with no miles" in result.warnings


def test_zero_total_gallons_is_fatal() -> None:
    result = build_result(
        [WorksheetRow("IN", 100.0, 0.0)],
        {"IN": 0.30},
    )

    assert not result.ok
    assert "total purchased gallons must be greater than zero" in result.errors


def test_zero_total_miles_is_fatal() -> None:
    result = build_result(
        [WorksheetRow("IN", 0.0, 10.0)],
        {"IN": 0.30},
    )

    assert not result.ok
    assert "total miles must be greater than zero" in result.errors
