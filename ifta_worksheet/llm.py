"""Plain-English explanations, including an optional OpenAI-compatible call."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from .models import WorksheetResult
from .report import DISCLAIMER

DEFAULT_BASE_URL = "http://localhost:11434/v1"
DEFAULT_MODEL = "llama3.2"

SYSTEM_PROMPT = (
    "You explain IFTA fuel-tax worksheet arithmetic in plain English. "
    "You never give tax advice and never tell the user what to file."
)


class LLMError(RuntimeError):
    """Raised when the optional explanation endpoint cannot be used."""


def local_explanation(result: WorksheetResult) -> str:
    """Build a deterministic explanation that works with no network at all."""

    if result.errors:
        lines = ["The worksheet has errors, so no calculation was produced:"]
        lines.extend(f"- {error}" for error in result.errors)
        return "\n".join(lines)

    lines = [f"Plain-English summary for {result.quarter}:", ""]
    lines.append(
        f"You reported {result.total_miles:,.1f} total miles and bought "
        f"{result.total_purchased_gallons:,.3f} gallons of fuel."
    )
    lines.append(
        f"Across the whole worksheet that works out to "
        f"{result.fleet_mpg:.3f} miles per gallon."
    )

    due = result.total_tax_due
    if due > 0:
        lines.append(f"After applying your supplied rates, the net amount due is ${due:,.2f}.")
    elif due < 0:
        lines.append(
            f"After applying your supplied rates, the net amount is a credit of ${abs(due):,.2f}."
        )
    else:
        lines.append("After applying your supplied rates, the net amount is $0.00.")

    positives = [row for row in result.rows if row.tax_due > 0]
    if positives:
        top = max(positives, key=lambda row: row.tax_due)
        lines.append(
            f"The largest positive amount is {top.jurisdiction} at ${top.tax_due:,.2f} "
            f"for {top.net_gallons:.3f} net taxable gallons."
        )

    credits = [row for row in result.rows if row.tax_due < 0]
    if credits:
        bottom = min(credits, key=lambda row: row.tax_due)
        lines.append(
            f"The largest credit is {bottom.jurisdiction} at ${abs(bottom.tax_due):,.2f} "
            "because more fuel was purchased there than the miles used."
        )

    if result.warnings:
        lines.append("Warnings to review:")
        lines.extend(f"- {warning}" for warning in result.warnings)
    else:
        lines.append("No validation warnings were found.")

    lines.extend(["", DISCLAIMER])
    return "\n".join(lines)


def build_prompt(result: WorksheetResult) -> str:
    """Build a compact prompt containing the worksheet figures and warnings."""

    lines = [
        "Explain this IFTA worksheet to an owner-operator trucker.",
        "Use plain English, keep it under 250 words, and do not give tax advice.",
        "Say which jurisdictions drive the net amount and mention any warnings.",
        f"End with exactly: {DISCLAIMER}",
        "",
        f"Quarter: {result.quarter}",
        f"Total miles: {result.total_miles:.3f}",
        f"Total purchased gallons: {result.total_purchased_gallons:.3f}",
        f"Fleet MPG: {result.fleet_mpg:.3f}",
        f"Net tax amount: {result.total_tax_due:.2f}",
        "",
        (
            "Jurisdiction rows (jurisdiction, miles, purchased gallons, taxable gallons, "
            "net gallons, rate, tax):"
        ),
    ]
    for row in result.rows:
        lines.append(
            f"- {row.jurisdiction}: {row.miles:.3f} miles, "
            f"{row.purchased_gallons:.3f} purchased gal, "
            f"{row.taxable_gallons:.3f} taxable gal, "
            f"{row.net_gallons:.3f} net gal, "
            f"{row.rate:.4f} rate, {row.tax_due:.2f} tax"
        )
    if result.warnings:
        lines.append("")
        lines.append("Warnings:")
        lines.extend(f"- {warning}" for warning in result.warnings)
    return "\n".join(lines)


def chat(
    prompt: str,
    *,
    base_url: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
    timeout: float = 30.0,
) -> str:
    """Ask an OpenAI-compatible chat endpoint for a plain-English explanation.

    The default endpoint is a local Ollama server. Environment variables can
    override the URL, model, and optional key. No key is required for Ollama.
    """

    base = (base_url or os.environ.get("IFTA_LLM_BASE_URL") or DEFAULT_BASE_URL).strip()
    selected_model = (model or os.environ.get("IFTA_LLM_MODEL") or DEFAULT_MODEL).strip()
    key = api_key if api_key is not None else os.environ.get("IFTA_LLM_API_KEY")

    url = base.rstrip("/")
    if not url.endswith("/chat/completions"):
        url = f"{url}/chat/completions"

    payload = {
        "model": selected_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "stream": False,
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    if key:
        request.add_header("Authorization", f"Bearer {key}")

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raise LLMError(
            f"endpoint returned HTTP {exc.code}; check the base URL and model"
        ) from exc
    except urllib.error.URLError as exc:
        raise LLMError(
            f"could not reach the endpoint at {url}; start Ollama or pass --base-url"
        ) from exc
    except OSError as exc:
        raise LLMError(f"could not reach the endpoint at {url}: {exc}") from exc

    try:
        parsed = json.loads(body)
        content = parsed["choices"][0]["message"]["content"]
    except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
        raise LLMError(
            "endpoint returned an unexpected response; expected OpenAI-compatible "
            "chat completions JSON"
        ) from exc

    if not isinstance(content, str) or not content.strip():
        raise LLMError("endpoint returned an empty explanation")
    return content.strip()
