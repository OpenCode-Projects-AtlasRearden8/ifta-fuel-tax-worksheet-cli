from __future__ import annotations

import csv
from pathlib import Path

import pytest

from ifta_worksheet.calc import build_result
from ifta_worksheet.models import WorksheetRow
from ifta_worksheet.report import (
    CSV_HEADER,
    console_summary,
    render_markdown,
    write_csv,
    write_outputs,
)


def _result():
    return build_result(
        [
            WorksheetRow("IN", 100.0, 5.0),
            WorksheetRow("IL", 200.0, 25.0),
        ],
        {"IN": 0.30, "IL": 0.40},
        {"IN": 4.0, "IL": 25.0},
        quarter="2026-Q4",
    )


def test_console_summary_includes_totals_and_warnings() -> None:
    text = console_summary(_result())

    assert "IFTA worksheet - 2026-Q4" in text
    assert "Fleet fuel economy: 10.000 mpg" in text
    assert "Net tax amount: -$0.50" in text
    assert "IN: receipt gap +1.000 gal" in text
    assert "Not tax advice" in text


def test_markdown_includes_table_totals_warnings_and_credit() -> None:
    text = render_markdown(_result())

    assert "# IFTA worksheet summary - 2026-Q4" in text
    assert "| IN | 100.0 | 5.000 | 10.000 | 5.000 | 0.3000 | $1.50 | 4.000 | 1.000 | receipt gap +1.000 gal |" in text
    assert "**-$0.50**" in text
    assert "## Warnings" in text
    assert "Asdale Dynamics, LLC" in text
    assert "Not tax advice" in text


def test_markdown_includes_errors() -> None:
    result = build_result([WorksheetRow("IN", 100.0, 10.0)], {})

    text = render_markdown(result)

    assert "## Errors" in text
    assert "missing rate for IN" in text
    assert "## Totals" not in text


def test_write_csv_has_stable_header_and_values(tmp_path: Path) -> None:
    path = write_csv(_result(), tmp_path / "nested" / "ifta-summary.csv")

    assert path.exists()
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)

    assert reader.fieldnames == CSV_HEADER
    assert rows[0]["jurisdiction"] == "IN"
    assert rows[0]["tax_due"] == "1.50"
    assert rows[0]["receipt_gap"] == "1.000"
    assert "receipt gap" in rows[0]["flags"]
    assert rows[1]["jurisdiction"] == "IL"
    assert rows[1]["tax_due"] == "-2.00"
    assert rows[1]["receipt_gap"] == "0.000"


def test_write_outputs_supports_both_and_single_formats(tmp_path: Path) -> None:
    both = write_outputs(_result(), tmp_path / "both")
    assert {path.name for path in both} == {"ifta-summary.csv", "ifta-summary.md"}

    only_csv = write_outputs(_result(), tmp_path / "csv", "csv")
    assert [path.name for path in only_csv] == ["ifta-summary.csv"]

    only_md = write_outputs(_result(), tmp_path / "md", "md")
    assert [path.name for path in only_md] == ["ifta-summary.md"]


def test_write_outputs_rejects_unknown_format(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown output format"):
        write_outputs(_result(), tmp_path, "pdf")
