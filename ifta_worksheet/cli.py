"""Command-line interface for the IFTA fuel-tax worksheet helper."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .calc import build_result
from .io import InputError, load_rates, load_receipts, load_worksheet
from .llm import LLMError, build_prompt, chat, local_explanation
from .models import WorksheetResult
from .report import console_summary, write_outputs

SAMPLE_WORKSHEET = """jurisdiction,miles,gallons
IN,1450.2,210.5
IL,980.7,150.0
OH,760.4,0
KY,1120.0,175.0
TN,540.5,80.0
"""

SAMPLE_RECEIPTS = """jurisdiction,gallons
IN,130.5
IN,70.0
IL,150.0
KY,100.0
KY,75.0
TN,80.0
"""

SAMPLE_RATES = """jurisdiction,rate
IN,0.3100
IL,0.4200
OH,0.3000
KY,0.2700
TN,0.2500
"""


def _add_report_inputs(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("worksheet", type=Path, help="worksheet CSV with jurisdiction, miles, gallons")
    parser.add_argument(
        "--rates",
        type=Path,
        required=True,
        help="rate CSV with jurisdiction and rate per gallon",
    )
    parser.add_argument(
        "--receipts",
        type=Path,
        help="optional itemized receipt CSV with jurisdiction and gallons",
    )
    parser.add_argument(
        "--quarter",
        default="unspecified",
        help="label for the report, for example 2026-Q4 (default: unspecified)",
    )


def _load_result(args: argparse.Namespace) -> WorksheetResult:
    worksheet = load_worksheet(args.worksheet)
    rates = load_rates(args.rates)
    receipts = load_receipts(args.receipts) if args.receipts is not None else None
    quarter = (args.quarter or "").strip() or "unspecified"
    return build_result(worksheet, rates, receipts, quarter=quarter)


def _cmd_sample(args: argparse.Namespace) -> int:
    out_dir: Path = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "worksheet.csv": SAMPLE_WORKSHEET,
        "receipts.csv": SAMPLE_RECEIPTS,
        "rates.csv": SAMPLE_RATES,
    }
    existing = [out_dir / name for name in files if (out_dir / name).exists()]
    if existing and not args.force:
        names = ", ".join(str(path) for path in existing)
        print(
            f"error: refusing to overwrite existing sample file(s): {names}. "
            "Use --force to replace them.",
            file=sys.stderr,
        )
        return 1

    for name, text in files.items():
        (out_dir / name).write_text(text, encoding="utf-8")

    print(f"Wrote sample files in {out_dir}:")
    for name in files:
        print(f"  {out_dir / name}")
    print("Sample rates are illustrative only; replace them with rates from your jurisdiction.")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    result = _load_result(args)
    print(console_summary(result))
    if result.errors:
        return 1
    if result.warnings:
        print(f"\nOK with {len(result.warnings)} warning(s).")
    else:
        print("\nOK: no validation issues found.")
    return 0


def _cmd_compute(args: argparse.Namespace) -> int:
    result = _load_result(args)
    if result.errors:
        print(console_summary(result))
        print("\nNo files written.", file=sys.stderr)
        return 2

    created = write_outputs(result, args.out, args.format)
    print(console_summary(result))
    print("\nWrote:")
    for path in created:
        print(f"  {path}")
    return 0


def _cmd_explain(args: argparse.Namespace) -> int:
    result = _load_result(args)
    print(local_explanation(result))
    if result.errors:
        return 2

    if args.llm:
        print("\nAsking the configured OpenAI-compatible endpoint for an explanation...")
        try:
            answer = chat(build_prompt(result), base_url=args.base_url, model=args.model)
        except LLMError as exc:
            print(f"warning: {exc}", file=sys.stderr)
            print("Falling back to the local explanation above.", file=sys.stderr)
            return 0
        print("\nLLM explanation:")
        print(answer)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ifta-worksheet",
        description=(
            "Validate quarterly IFTA worksheet data, calculate per-jurisdiction tax, "
            "and export CSV or Markdown summaries. Runs offline; not tax advice."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    sample = subparsers.add_parser("sample", help="write sample worksheet, receipt, and rate CSVs")
    sample.add_argument(
        "--out",
        type=Path,
        default=Path("ifta-sample"),
        help="directory for sample files (default: ifta-sample)",
    )
    sample.add_argument("--force", action="store_true", help="replace existing sample files")
    sample.set_defaults(func=_cmd_sample)

    check = subparsers.add_parser(
        "check",
        help="validate a worksheet and print warnings without writing files",
    )
    _add_report_inputs(check)
    check.set_defaults(func=_cmd_check)

    compute = subparsers.add_parser(
        "compute",
        help="calculate the worksheet and write CSV and/or Markdown summaries",
    )
    _add_report_inputs(compute)
    compute.add_argument(
        "--out",
        type=Path,
        default=Path("."),
        help="output directory (default: current directory)",
    )
    compute.add_argument(
        "--format",
        choices=("both", "csv", "md"),
        default="both",
        help="output format (default: both)",
    )
    compute.set_defaults(func=_cmd_compute)

    explain = subparsers.add_parser(
        "explain",
        help="print a plain-English explanation, optionally through an LLM endpoint",
    )
    _add_report_inputs(explain)
    explain.add_argument(
        "--llm",
        action="store_true",
        help="also ask an OpenAI-compatible endpoint (default local Ollama)",
    )
    explain.add_argument(
        "--base-url",
        help="override endpoint base URL, for example http://localhost:11434/v1",
    )
    explain.add_argument("--model", help="override the endpoint model name")
    explain.set_defaults(func=_cmd_explain)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
