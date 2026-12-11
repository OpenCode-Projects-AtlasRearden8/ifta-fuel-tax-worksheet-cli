"""Console, CSV, and Markdown output for IFTA worksheet results."""

from __future__ import annotations

import csv
from pathlib import Path

from .models import WorksheetResult

DISCLAIMER = (
    "Not tax advice. Verify every rate and figure with your jurisdiction before filing."
)

CSV_HEADER = [
    "jurisdiction",
    "miles",
    "purchased_gallons",
    "taxable_gallons",
    "net_gallons",
    "rate",
    "tax_due",
    "receipt_gallons",
    "receipt_gap",
    "flags",
]

CSV_FILENAME = "ifta-summary.csv"
MARKDOWN_FILENAME = "ifta-summary.md"


def _optional(value: float | None, places: int) -> str:
    if value is None:
        return ""
    return f"{value:.{places}f}"


def _cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _money(value: float) -> str:
    if value < 0:
        return f"-${abs(value):,.2f}"
    return f"${value:,.2f}"


def console_summary(result: WorksheetResult) -> str:
    """Build a compact plain-text summary suitable for a terminal."""

    lines = [f"IFTA worksheet - {result.quarter}", ""]

    if result.errors:
        lines.append("Errors:")
        lines.extend(f"  - {error}" for error in result.errors)
        lines.append("")

    if result.rows:
        header = (
            f"{'Jur':<4}{'Miles':>11}{'Purchased':>12}{'Taxable':>12}"
            f"{'Net gal':>11}{'Rate':>8}{'Tax':>11}  Flags"
        )
        lines.append(header)
        lines.append("-" * len(header))
        for row in result.rows:
            lines.append(
                f"{row.jurisdiction:<4}{row.miles:>11.1f}{row.purchased_gallons:>12.3f}"
                f"{row.taxable_gallons:>12.3f}{row.net_gallons:>11.3f}"
                f"{row.rate:>8.4f}{row.tax_due:>11.2f}  {'; '.join(row.flags)}"
            )
        lines.append("-" * len(header))
        lines.append(f"Total miles: {result.total_miles:,.1f}")
        lines.append(f"Total purchased gallons: {result.total_purchased_gallons:,.3f}")
        lines.append(f"Fleet fuel economy: {result.fleet_mpg:.3f} mpg")
        lines.append(
            f"Net tax amount: {_money(result.total_tax_due)} "
            "(positive = due, negative = credit)"
        )
        lines.append("")

    if result.warnings:
        lines.append("Warnings:")
        lines.extend(f"  - {warning}" for warning in result.warnings)
        lines.append("")

    lines.append(DISCLAIMER)
    return "\n".join(lines)


def render_markdown(result: WorksheetResult) -> str:
    """Render a Markdown report with totals, jurisdiction rows, and warnings."""

    quarter = _cell(result.quarter)
    lines = [
        f"# IFTA worksheet summary - {quarter}",
        "",
        f"> {DISCLAIMER}",
        "",
    ]

    if result.errors:
        lines.append("## Errors")
        lines.append("")
        lines.extend(f"- {_cell(error)}" for error in result.errors)
        lines.append("")

    if result.rows:
        due_note = "positive means due, negative means credit"
        lines.extend(
            [
                "## Totals",
                "",
                f"- **Total miles:** {result.total_miles:,.1f}",
                f"- **Total purchased gallons:** {result.total_purchased_gallons:,.3f}",
                f"- **Fleet fuel economy:** {result.fleet_mpg:.3f} mpg",
                f"- **Net tax amount:** {_money(result.total_tax_due)} ({due_note})",
                "",
                "## Jurisdictions",
                "",
                "| Jurisdiction | Miles | Purchased gal | Taxable gal | Net gal | Rate | Tax | Receipt gal | Receipt gap | Flags |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for row in result.rows:
            lines.append(
                "| "
                + " | ".join(
                    [
                        _cell(row.jurisdiction),
                        f"{row.miles:,.1f}",
                        f"{row.purchased_gallons:,.3f}",
                        f"{row.taxable_gallons:,.3f}",
                        f"{row.net_gallons:,.3f}",
                        f"{row.rate:.4f}",
                        _money(row.tax_due),
                        _optional(row.receipt_gallons, 3),
                        _optional(row.receipt_gap, 3),
                        _cell("; ".join(row.flags)),
                    ]
                )
                + " |"
            )
        lines.append(
            "| **Total** | "
            f"**{result.total_miles:,.1f}** | "
            f"**{result.total_purchased_gallons:,.3f}** | "
            f"**{result.total_taxable_gallons:,.3f}** | "
            f"**{result.total_net_gallons:,.3f}** |  | "
            f"**{_money(result.total_tax_due)}** |  |  |  |"
        )
        lines.append("")

    if result.warnings:
        lines.append("## Warnings")
        lines.append("")
        lines.extend(f"- {_cell(warning)}" for warning in result.warnings)
        lines.append("")

    lines.extend(
        [
            "---",
            "",
            (
                "Generated by `ifta-worksheet` from Asdale Dynamics, LLC. "
                "The tool runs locally and uploads nothing; rates are supplied by the user."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def write_csv(result: WorksheetResult, path: Path) -> Path:
    """Write the jurisdiction summary as CSV."""

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(CSV_HEADER)
        for row in result.rows:
            writer.writerow(
                [
                    row.jurisdiction,
                    f"{row.miles:.3f}",
                    f"{row.purchased_gallons:.3f}",
                    f"{row.taxable_gallons:.3f}",
                    f"{row.net_gallons:.3f}",
                    f"{row.rate:.4f}",
                    f"{row.tax_due:.2f}",
                    _optional(row.receipt_gallons, 3),
                    _optional(row.receipt_gap, 3),
                    "; ".join(row.flags),
                ]
            )
    return path


def write_markdown(result: WorksheetResult, path: Path) -> Path:
    """Write the summary as a Markdown report."""

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_markdown(result), encoding="utf-8")
    return path


def write_outputs(
    result: WorksheetResult, out_dir: Path, output_format: str = "both"
) -> list[Path]:
    """Write the requested output files and return their paths."""

    if output_format not in {"both", "csv", "md"}:
        raise ValueError(f"unknown output format: {output_format}")

    created: list[Path] = []
    if output_format in {"both", "csv"}:
        created.append(write_csv(result, out_dir / CSV_FILENAME))
    if output_format in {"both", "md"}:
        created.append(write_markdown(result, out_dir / MARKDOWN_FILENAME))
    return created
