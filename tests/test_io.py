from __future__ import annotations

from pathlib import Path

import pytest

from ifta_worksheet.io import InputError, load_rates, load_receipts, load_worksheet
from ifta_worksheet.models import WorksheetRow


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_load_worksheet_normalizes_headers_and_codes(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "worksheet.csv",
        " Jurisdiction , Miles , Gallons , Notes\nin,100.5,10.25,first stop\n",
    )

    assert load_worksheet(path) == [WorksheetRow("IN", 100.5, 10.25)]


def test_load_worksheet_reports_missing_column(tmp_path: Path) -> None:
    path = _write(tmp_path / "worksheet.csv", "jurisdiction,miles\nIN,10\n")

    with pytest.raises(InputError, match="missing required column"):
        load_worksheet(path)


def test_load_worksheet_reports_bad_number(tmp_path: Path) -> None:
    path = _write(tmp_path / "worksheet.csv", "jurisdiction,miles,gallons\nIN,abc,10\n")

    with pytest.raises(InputError, match="not a number"):
        load_worksheet(path)


def test_load_worksheet_reports_blank_number(tmp_path: Path) -> None:
    path = _write(tmp_path / "worksheet.csv", "jurisdiction,miles,gallons\nIN,,10\n")

    with pytest.raises(InputError, match="miles is blank"):
        load_worksheet(path)


def test_load_worksheet_rejects_negative_values(tmp_path: Path) -> None:
    path = _write(tmp_path / "worksheet.csv", "jurisdiction,miles,gallons\nIN,-1,10\n")

    with pytest.raises(InputError, match="cannot be negative"):
        load_worksheet(path)


def test_load_worksheet_rejects_duplicate_jurisdiction(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "worksheet.csv",
        "jurisdiction,miles,gallons\nIN,10,1\nIN,20,2\n",
    )

    with pytest.raises(InputError, match="duplicate jurisdiction IN"):
        load_worksheet(path)


def test_load_worksheet_rejects_non_two_letter_code(tmp_path: Path) -> None:
    path = _write(tmp_path / "worksheet.csv", "jurisdiction,miles,gallons\nIndiana,10,1\n")

    with pytest.raises(InputError, match="two-letter code"):
        load_worksheet(path)


def test_load_worksheet_rejects_non_finite_number(tmp_path: Path) -> None:
    path = _write(tmp_path / "worksheet.csv", "jurisdiction,miles,gallons\nIN,nan,1\n")

    with pytest.raises(InputError, match="finite number"):
        load_worksheet(path)


def test_load_worksheet_rejects_empty_file(tmp_path: Path) -> None:
    path = _write(tmp_path / "worksheet.csv", "")

    with pytest.raises(InputError, match="empty"):
        load_worksheet(path)


def test_load_worksheet_rejects_header_only(tmp_path: Path) -> None:
    path = _write(tmp_path / "worksheet.csv", "jurisdiction,miles,gallons\n")

    with pytest.raises(InputError, match="no data rows"):
        load_worksheet(path)


def test_load_worksheet_rejects_extra_values(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "worksheet.csv",
        "jurisdiction,miles,gallons\nIN,10,1,extra\n",
    )

    with pytest.raises(InputError, match="more values than the header"):
        load_worksheet(path)


def test_load_worksheet_rejects_duplicate_column_names(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "worksheet.csv",
        "jurisdiction,miles,Miles,gallons\nIN,10,10,1\n",
    )

    with pytest.raises(InputError, match="duplicate column names"):
        load_worksheet(path)


def test_load_worksheet_reports_missing_file(tmp_path: Path) -> None:
    with pytest.raises(InputError, match="cannot open"):
        load_worksheet(tmp_path / "missing.csv")


def test_load_receipts_aggregates_multiple_rows(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "receipts.csv",
        "jurisdiction,gallons\nIN,5\nIN,2.5\nOH,1\n",
    )

    assert load_receipts(path) == {"IN": 7.5, "OH": 1.0}


def test_load_receipts_rejects_negative_gallons(tmp_path: Path) -> None:
    path = _write(tmp_path / "receipts.csv", "jurisdiction,gallons\nIN,-1\n")

    with pytest.raises(InputError, match="cannot be negative"):
        load_receipts(path)


def test_load_rates_reads_values(tmp_path: Path) -> None:
    path = _write(tmp_path / "rates.csv", "jurisdiction,rate\nin,0.31\nON,0.14\n")

    assert load_rates(path) == {"IN": 0.31, "ON": 0.14}


def test_load_rates_rejects_duplicate(tmp_path: Path) -> None:
    path = _write(tmp_path / "rates.csv", "jurisdiction,rate\nIN,0.31\nIN,0.32\n")

    with pytest.raises(InputError, match="duplicate rate for IN"):
        load_rates(path)


def test_load_rates_rejects_negative_rate(tmp_path: Path) -> None:
    path = _write(tmp_path / "rates.csv", "jurisdiction,rate\nIN,-0.01\n")

    with pytest.raises(InputError, match="cannot be negative"):
        load_rates(path)
