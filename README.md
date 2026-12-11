# IFTA Fuel-Tax Worksheet CLI

An offline-first Python command-line tool for owner-operator truckers and very
small fleets who prepare their own quarterly IFTA fuel-tax worksheets. It reads
a small worksheet CSV, an optional itemized-receipts CSV, and a rate table you
supply, then validates the data, calculates net tax by jurisdiction, flags gaps,
and writes CSV and Markdown summaries.

It does arithmetic and validation. It does **not** give tax advice, file a
return, or bundle official rates.

**Built and maintained by [Asdale Dynamics, LLC](https://dylanasdale.github.io).**

## Why this exists

A quarterly worksheet usually starts as an ELD export, a stack of fuel receipts,
and a spreadsheet. The spreadsheet does not know which jurisdiction is missing a
rate, does not compare receipts with reported gallons, and is easy to break.
This tool keeps the workflow small and local:

- One row per jurisdiction for miles and purchased gallons.
- Optional itemized receipts to reconcile gallons bought.
- A rate table you control, so no stale built-in rates are presented as official.
- Clear warnings for missing rates, receipt gaps, and unusual rows.
- CSV and Markdown output you can keep, print, or hand to a bookkeeper.
- An optional plain-English explanation through a local Ollama endpoint.

## Requirements

- Python 3.10 or newer.
- No third-party runtime dependencies.
- `pytest` only for the test suite.

## Install

From this project folder:

```bash
python -m pip install -e .
```

That installs the `ifta-worksheet` command. You can also run the package without
installing it:

```bash
python -m ifta_worksheet --help
```

The rest of this README uses `python -m ifta_worksheet` because it works in both
cases. If you installed the package, `ifta-worksheet` is equivalent.

## Usage

Copy and paste these commands from the project folder. The sample command writes
three small CSV files into `demo/`:

```bash
python -m ifta_worksheet sample --out demo
```

Validate the sample without writing any reports:

```bash
python -m ifta_worksheet check demo/worksheet.csv \
  --rates demo/rates.csv \
  --receipts demo/receipts.csv \
  --quarter 2026-Q4
```

Calculate the worksheet and write both summary formats into `demo/reports/`:

```bash
python -m ifta_worksheet compute demo/worksheet.csv \
  --rates demo/rates.csv \
  --receipts demo/receipts.csv \
  --quarter 2026-Q4 \
  --out demo/reports
```

Print a plain-English local explanation (no network):

```bash
python -m ifta_worksheet explain demo/worksheet.csv \
  --rates demo/rates.csv \
  --receipts demo/receipts.csv \
  --quarter 2026-Q4
```

The sample data deliberately contains one receipt gap and one jurisdiction with
miles but no fuel purchased, so `check` and `compute` have warnings to display.
The sample rates are illustrative only. Replace them with rates from your own
jurisdiction or tax service before using real data.

Run the offline test suite:

```bash
python -m pytest
```

### Output formats

`compute` writes `ifta-summary.csv` and `ifta-summary.md` by default. Limit the
output with `--format`:

```bash
python -m ifta_worksheet compute demo/worksheet.csv \
  --rates demo/rates.csv \
  --quarter 2026-Q4 \
  --out demo/csv-only \
  --format csv

python -m ifta_worksheet compute demo/worksheet.csv \
  --rates demo/rates.csv \
  --quarter 2026-Q4 \
  --out demo/md-only \
  --format md
```

## Input files

### Worksheet CSV

Required columns, in any order. Extra columns such as `notes` are ignored.

| Column | Required | Meaning |
| --- | --- | --- |
| `jurisdiction` | Yes | Two-letter code such as `IN`, `IL`, `OH`, `ON`, or `BC`. |
| `miles` | Yes | Total miles traveled in that jurisdiction for the quarter. |
| `gallons` | Yes | Gallons purchased in that jurisdiction and treated as tax-paid. |

Example:

```csv
jurisdiction,miles,gallons
IN,1450.2,210.5
IL,980.7,150.0
OH,760.4,0
KY,1120.0,175.0
TN,540.5,80.0
```

Each jurisdiction may appear only once in the worksheet. Duplicate rows are
rejected so a double paste cannot silently double a state's miles.

### Rate CSV

Required columns: `jurisdiction` and `rate`. The rate is dollars per gallon for
the quarter. Each code may appear only once.

```csv
jurisdiction,rate
IN,0.3100
IL,0.4200
OH,0.3000
KY,0.2700
TN,0.2500
```

The tool ships no authoritative rate table. Rates change by quarter and by
jurisdiction, so you must supply the current values you rely on.

### Receipts CSV (optional)

Required columns: `jurisdiction` and `gallons`. Multiple rows for the same
jurisdiction are expected and are added together.

```csv
jurisdiction,gallons
IN,130.5
IN,70.0
IL,150.0
KY,100.0
KY,75.0
TN,80.0
```

When `--receipts` is supplied, the tool compares the worksheet's purchased
gallons with the receipt total for each jurisdiction. A difference larger than
0.5 gallons is flagged as a receipt gap. A jurisdiction with purchased gallons
but no itemized receipts is also flagged.

## How the calculation works

1. Sum miles and purchased gallons across all worksheet rows.
2. Compute fleet miles per gallon: `total miles / total purchased gallons`.
3. For each jurisdiction, compute taxable gallons: `jurisdiction miles / fleet MPG`.
4. Compute net gallons: `taxable gallons - purchased gallons`.
5. Compute the row amount: `net gallons * your rate`, rounded half-up to cents.
6. Sum the rounded row amounts to get the worksheet total.

A positive row amount means tax due for that jurisdiction. A negative row amount
means a credit for fuel purchased there. The total follows the same convention.

Worked example with 10 MPG fleet economy:

| Jurisdiction | Miles | Purchased gal | Taxable gal | Net gal | Rate | Amount |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| IN | 100 | 5 | 10 | +5 | 0.30 | $1.50 |
| IL | 200 | 25 | 20 | -5 | 0.40 | -$2.00 |
| **Total** | **300** | **30** | **30** | **0** |  | **-$0.50** |

This is the same allocation logic used in a basic IFTA worksheet, but you remain
responsible for verifying rates, jurisdiction codes, and filing rules.

## Warnings, errors, and exit codes

The tool separates fatal input problems from warnings you may want to review.

Fatal errors (no report is written):

- A worksheet jurisdiction has no rate in the rate table.
- A receipt jurisdiction has no matching worksheet row.
- Total miles or total purchased gallons is zero.
- A CSV is malformed, has duplicate worksheet jurisdictions, duplicates rates,
  uses a non-numeric or negative value, or has a bad jurisdiction code.

Warnings (report is still written):

- Receipt total differs from worksheet purchased gallons by more than 0.5 gallons.
- A jurisdiction has purchased gallons but no itemized receipts.
- A jurisdiction has miles but no fuel purchased there.
- A jurisdiction has fuel purchased but zero miles.

Exit codes:

| Command | `0` | `1` | `2` |
| --- | --- | --- | --- |
| `check` | No fatal errors (warnings allowed) | Fatal validation errors | CSV could not be read |
| `compute` | Reports written | Not used | Fatal validation or input error; no files written |
| `explain` | Explanation printed | Not used | Fatal validation or input error |

## Optional local LLM explanation

`explain` always prints a deterministic local explanation. Add `--llm` to also
ask an OpenAI-compatible chat endpoint. The default is a local Ollama server:

```bash
python -m ifta_worksheet explain demo/worksheet.csv \
  --rates demo/rates.csv \
  --receipts demo/receipts.csv \
  --quarter 2026-Q4 \
  --llm
```

Override the endpoint or model:

```bash
python -m ifta_worksheet explain demo/worksheet.csv \
  --rates demo/rates.csv \
  --receipts demo/receipts.csv \
  --quarter 2026-Q4 \
  --llm \
  --base-url http://localhost:11434/v1 \
  --model llama3.2
```

Environment variables are also supported:

```bash
export IFTA_LLM_BASE_URL=http://localhost:11434/v1
export IFTA_LLM_MODEL=llama3.2

# Optional: only for a remote OpenAI-compatible server that requires a key.
export IFTA_LLM_API_KEY=your-key-here

python -m ifta_worksheet explain demo/worksheet.csv \
  --rates demo/rates.csv \
  --quarter 2026-Q4 \
  --llm
```

No key is required for Ollama. If the endpoint is unavailable or returns an
unexpected response, the command keeps the local explanation and prints a
warning instead of failing. Nothing is uploaded unless you pass `--llm` and
point it at an endpoint that is not local.

## Output columns

`ifta-summary.csv` has a stable header:

```text
jurisdiction,miles,purchased_gallons,taxable_gallons,net_gallons,rate,tax_due,receipt_gallons,receipt_gap,flags
```

The Markdown report includes totals, a jurisdiction table, warnings, the
disclaimer, and the Asdale Dynamics credit.

## Tests and offline behavior

The test suite covers CSV parsing, validation, allocation math, rounding, receipt
reconciliation, CSV/Markdown output, CLI exit codes, and the optional LLM payload.
All tests run offline and make no network calls:

```bash
python -m pytest
```

The runtime has no network calls except the optional `explain --llm` request.
There is no telemetry, no account, and no bundled secret or API key.

## Project layout

```text
ifta_worksheet/     package code
  calc.py           validation and allocation arithmetic
  cli.py            command-line interface and sample data
  io.py             CSV readers
  llm.py            local explanation and optional chat request
  models.py         data classes
  report.py         console, CSV, and Markdown output
tests/              offline pytest suite
idea.md             product rationale
LICENSE             MIT license
pyproject.toml      packaging and test configuration
```

## Disclaimer

This project is not tax advice and is not affiliated with IFTA, Inc. or any
jurisdiction. It performs arithmetic on the data and rates you provide. Rates,
jurisdiction codes, filing rules, and recordkeeping requirements change; verify
them with the appropriate jurisdiction or a qualified professional before filing.

## License

MIT License. Copyright (c) 2026 Asdale Dynamics, LLC. See [LICENSE](LICENSE).

Built by Asdale Dynamics, LLC — plain-English AI education, practical tools, and
local-first software.
