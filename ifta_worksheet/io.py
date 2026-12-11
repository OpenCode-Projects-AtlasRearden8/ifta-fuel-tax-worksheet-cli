"""CSV readers for worksheets, itemized receipts, and rate tables."""

from __future__ import annotations

import csv
import math
import re
from pathlib import Path

from .models import WorksheetRow

JURISDICTION_RE = re.compile(r"^[A-Z]{2}$")


class InputError(ValueError):
    """Raised when a worksheet, receipt, or rate file cannot be read."""


def _read_csv(path: Path) -> tuple[list[str], list[tuple[int, dict[str, str]]]]:
    try:
        handle = path.open("r", encoding="utf-8-sig", newline="")
    except OSError as exc:
        raise InputError(f"cannot open {path}: {exc.strerror or exc}") from exc

    with handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise InputError(f"{path} is empty; expected a CSV header")
        fieldnames = [name.strip().lower() for name in reader.fieldnames]
        if len(fieldnames) != len(set(fieldnames)):
            raise InputError(f"{path} has duplicate column names")
        reader.fieldnames = fieldnames

        rows: list[tuple[int, dict[str, str]]] = []
        for raw in reader:
            if None in raw:
                raise InputError(f"{path} line {reader.line_num} has more values than the header")
            if all((value or "").strip() == "" for value in raw.values()):
                continue
            rows.append((reader.line_num, raw))

    if not rows:
        raise InputError(f"{path} has no data rows")
    return fieldnames, rows


def _require_columns(fieldnames: list[str], required: tuple[str, ...], path: Path) -> None:
    missing = [name for name in required if name not in fieldnames]
    if missing:
        raise InputError(f"{path} is missing required column(s): {', '.join(missing)}")


def _jurisdiction(value: str | None, path: Path, line: int) -> str:
    code = (value or "").strip().upper()
    if not JURISDICTION_RE.fullmatch(code):
        raise InputError(
            f"{path} line {line}: jurisdiction {value!r} must be a two-letter code such as IN or ON"
        )
    return code


def _number(value: str | None, path: Path, line: int, column: str) -> float:
    text = (value or "").strip()
    if text == "":
        raise InputError(f"{path} line {line}: {column} is blank")
    try:
        number = float(text)
    except ValueError as exc:
        raise InputError(f"{path} line {line}: {column} {text!r} is not a number") from exc
    if not math.isfinite(number):
        raise InputError(f"{path} line {line}: {column} must be a finite number")
    if number < 0:
        raise InputError(f"{path} line {line}: {column} cannot be negative")
    return number


def load_worksheet(path: Path) -> list[WorksheetRow]:
    """Load jurisdiction, miles, and purchased gallons from a worksheet CSV."""

    fieldnames, rows = _read_csv(path)
    _require_columns(fieldnames, ("jurisdiction", "miles", "gallons"), path)

    worksheet: list[WorksheetRow] = []
    seen: dict[str, int] = {}
    for line, raw in rows:
        code = _jurisdiction(raw.get("jurisdiction"), path, line)
        if code in seen:
            raise InputError(
                f"{path} line {line}: duplicate jurisdiction {code} (first seen on line {seen[code]})"
            )
        seen[code] = line
        worksheet.append(
            WorksheetRow(
                jurisdiction=code,
                miles=_number(raw.get("miles"), path, line, "miles"),
                gallons=_number(raw.get("gallons"), path, line, "gallons"),
            )
        )
    return worksheet


def load_receipts(path: Path) -> dict[str, float]:
    """Load itemized fuel receipts and total the gallons per jurisdiction."""

    fieldnames, rows = _read_csv(path)
    _require_columns(fieldnames, ("jurisdiction", "gallons"), path)

    totals: dict[str, float] = {}
    for line, raw in rows:
        code = _jurisdiction(raw.get("jurisdiction"), path, line)
        gallons = _number(raw.get("gallons"), path, line, "gallons")
        totals[code] = totals.get(code, 0.0) + gallons
    return totals


def load_rates(path: Path) -> dict[str, float]:
    """Load a user-supplied rate per gallon for each jurisdiction."""

    fieldnames, rows = _read_csv(path)
    _require_columns(fieldnames, ("jurisdiction", "rate"), path)

    rates: dict[str, float] = {}
    for line, raw in rows:
        code = _jurisdiction(raw.get("jurisdiction"), path, line)
        if code in rates:
            raise InputError(f"{path} line {line}: duplicate rate for {code}")
        rates[code] = _number(raw.get("rate"), path, line, "rate")
    return rates
