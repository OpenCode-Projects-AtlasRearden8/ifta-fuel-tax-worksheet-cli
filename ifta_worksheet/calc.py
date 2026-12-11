"""IFTA allocation arithmetic and validation."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from .models import JurisdictionResult, WorksheetResult, WorksheetRow

RECEIPT_TOLERANCE_GALLONS = 0.5


def round_money(value: float) -> float:
    """Round a money amount half-up to cents."""

    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def build_result(
    worksheet: list[WorksheetRow],
    rates: dict[str, float],
    receipts: dict[str, float] | None = None,
    quarter: str = "unspecified",
) -> WorksheetResult:
    """Validate the inputs and calculate net IFTA tax by jurisdiction.

    The fleet miles-per-gallon is total miles divided by total purchased
    gallons. Each jurisdiction's taxable gallons are its miles divided by
    that fleet MPG. Tax is the difference between taxable and purchased
    gallons multiplied by the user-supplied rate.
    """

    errors: list[str] = []
    warnings: list[str] = []

    if not worksheet:
        errors.append("worksheet has no data rows")
    if not rates:
        errors.append("rate table has no data rows")

    total_miles = sum(row.miles for row in worksheet)
    total_gallons = sum(row.gallons for row in worksheet)

    if total_miles <= 0:
        errors.append("total miles must be greater than zero")
    if total_gallons <= 0:
        errors.append("total purchased gallons must be greater than zero")

    worksheet_codes = {row.jurisdiction for row in worksheet}
    for row in worksheet:
        if row.jurisdiction not in rates:
            errors.append(f"missing rate for {row.jurisdiction}; add it to the rate table")

    if receipts is not None:
        for code in sorted(receipts):
            if code not in worksheet_codes:
                errors.append(f"receipt jurisdiction {code} has no matching worksheet row")

    if errors:
        return WorksheetResult(
            quarter=quarter,
            rows=[],
            total_miles=total_miles,
            total_purchased_gallons=total_gallons,
            fleet_mpg=0.0,
            total_tax_due=0.0,
            warnings=warnings,
            errors=errors,
        )

    fleet_mpg = total_miles / total_gallons
    rows: list[JurisdictionResult] = []

    for row in worksheet:
        taxable_gallons = row.miles / fleet_mpg
        net_gallons = taxable_gallons - row.gallons
        rate = rates[row.jurisdiction]
        tax_due = round_money(net_gallons * rate)
        flags: list[str] = []

        if row.miles > 0 and row.gallons == 0:
            flags.append("no fuel purchased here")
        if row.miles == 0 and row.gallons > 0:
            flags.append("fuel purchased with no miles")

        receipt_gallons: float | None = None
        receipt_gap: float | None = None
        if receipts is not None:
            receipt_gallons = receipts.get(row.jurisdiction)
            if receipt_gallons is None:
                if row.gallons > 0:
                    flags.append("no itemized receipts")
            else:
                receipt_gap = row.gallons - receipt_gallons
                if abs(receipt_gap) > RECEIPT_TOLERANCE_GALLONS:
                    flags.append(f"receipt gap {receipt_gap:+.3f} gal")

        for flag in flags:
            warnings.append(f"{row.jurisdiction}: {flag}")

        rows.append(
            JurisdictionResult(
                jurisdiction=row.jurisdiction,
                miles=row.miles,
                purchased_gallons=row.gallons,
                taxable_gallons=taxable_gallons,
                net_gallons=net_gallons,
                rate=rate,
                tax_due=tax_due,
                receipt_gallons=receipt_gallons,
                receipt_gap=receipt_gap,
                flags=tuple(flags),
            )
        )

    total_tax_due = round_money(sum(row.tax_due for row in rows))
    return WorksheetResult(
        quarter=quarter,
        rows=rows,
        total_miles=total_miles,
        total_purchased_gallons=total_gallons,
        fleet_mpg=fleet_mpg,
        total_tax_due=total_tax_due,
        warnings=warnings,
        errors=errors,
    )
