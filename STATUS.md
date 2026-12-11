# Status

## What was built

A complete, offline-first Python CLI named `ifta-worksheet` for owner-operators
who prepare quarterly IFTA fuel-tax worksheets.

- CSV worksheet input: `jurisdiction,miles,gallons`.
- Optional itemized receipts input: `jurisdiction,gallons` (multiple rows per
  jurisdiction are totaled).
- User-supplied rate table: `jurisdiction,rate`.
- Validation for malformed CSVs, duplicate worksheet/rate rows, negative or
  non-finite numbers, missing rates, unknown receipt jurisdictions, zero totals,
  receipt gaps larger than 0.5 gallons, miles with no fuel purchase, and fuel
  purchases with no miles.
- Fleet-MPG allocation of taxable gallons, net gallons, and net tax per
  jurisdiction, with half-up rounding to cents.
- CSV and Markdown summary export with warnings and a clear not-tax-advice
  disclaimer.
- Deterministic local plain-English explanation.
- Optional OpenAI-compatible chat request, defaulting to local Ollama at
  `http://localhost:11434/v1`, with graceful fallback when unavailable.
- Sample command that writes worksheet, receipts, and illustrative rate CSVs.
- `pytest` suite, README with copy-paste usage, MIT LICENSE with the required
  copyright line, and Asdale Dynamics, LLC credit.

## How to run

From this folder:

```bash
python -m pip install -e .

python -m ifta_worksheet sample --out demo

python -m ifta_worksheet check demo/worksheet.csv \
  --rates demo/rates.csv \
  --receipts demo/receipts.csv \
  --quarter 2026-Q4

python -m ifta_worksheet compute demo/worksheet.csv \
  --rates demo/rates.csv \
  --receipts demo/receipts.csv \
  --quarter 2026-Q4 \
  --out demo/reports

python -m ifta_worksheet explain demo/worksheet.csv \
  --rates demo/rates.csv \
  --receipts demo/receipts.csv \
  --quarter 2026-Q4

python -m pytest
```

Optional local LLM explanation:

```bash
python -m ifta_worksheet explain demo/worksheet.csv \
  --rates demo/rates.csv \
  --receipts demo/receipts.csv \
  --quarter 2026-Q4 \
  --llm
```

No key is required for Ollama. `IFTA_LLM_BASE_URL`, `IFTA_LLM_MODEL`, and
`IFTA_LLM_API_KEY` can override the defaults.

## Verification results

- `python3 -m pytest -q` — `60 passed`.
- `python3 -m ruff check .` — all checks passed.
- `python3 -m mypy ifta_worksheet` — success, no issues in 8 source files.
- `python3 -m compileall -q ifta_worksheet tests` — completed successfully.
- Editable install in a fresh virtual environment built and installed
  `ifta-worksheet 1.0.0`; the installed `ifta-worksheet --version` command ran.
- End-to-end sample flow: `sample` wrote the three CSVs, `check` exited 0 with
  the two intended sample warnings, and `compute` wrote
  `ifta-summary.csv` and `ifta-summary.md`.
- `explain` printed the local explanation, and `--llm` fell back to that local
  explanation when pointed at an unreachable endpoint.
- No `.github/workflows` files, secrets, API keys, or personal data were added.

## Known gaps

- Official rates are not bundled or fetched; the user must supply the correct
  quarterly rate table. Sample rates are illustrative only.
- Inputs are CSV files; ELD exports, receipt images, and paper receipts are not
  parsed automatically.
- There is no interactive worksheet editor; users prepare the CSV in a
  spreadsheet or another tool.
- The calculation is the standard fleet-MPG allocation for one worksheet. It
  does not model bulk-fuel blending, trip permits, or jurisdiction-specific
  filing exceptions.
- The optional LLM explanation is cosmetic and dependent on the configured
  model. It is not tax advice and is never required.
