from __future__ import annotations

from pathlib import Path

import pytest

from ifta_worksheet.cli import main
from ifta_worksheet.llm import LLMError


def _inputs(tmp_path: Path, *, receipts: str | None = None):
    worksheet = tmp_path / "worksheet.csv"
    worksheet.write_text(
        "jurisdiction,miles,gallons\nIN,100,5\nIL,200,25\n",
        encoding="utf-8",
    )
    rates = tmp_path / "rates.csv"
    rates.write_text("jurisdiction,rate\nIN,0.30\nIL,0.40\n", encoding="utf-8")
    receipt_path = tmp_path / "receipts.csv"
    receipt_path.write_text(
        receipts if receipts is not None else "jurisdiction,gallons\nIN,5\nIL,25\n",
        encoding="utf-8",
    )
    return worksheet, rates, receipt_path


def _run_compute(worksheet: Path, rates: Path, receipts: Path, out: Path) -> int:
    return main(
        [
            "compute",
            str(worksheet),
            "--rates",
            str(rates),
            "--receipts",
            str(receipts),
            "--quarter",
            "2026-Q4",
            "--out",
            str(out),
        ]
    )


def test_sample_writes_files_and_refuses_overwrite(tmp_path: Path, capsys) -> None:
    out = tmp_path / "sample"

    assert main(["sample", "--out", str(out)]) == 0
    captured = capsys.readouterr()
    assert "illustrative" in captured.out
    assert "jurisdiction,miles,gallons" in (out / "worksheet.csv").read_text(encoding="utf-8")
    assert (out / "receipts.csv").exists()
    assert (out / "rates.csv").exists()

    assert main(["sample", "--out", str(out)]) == 1
    assert "refusing to overwrite" in capsys.readouterr().err

    assert main(["sample", "--out", str(out), "--force"]) == 0
    capsys.readouterr()


def test_sample_flows_through_check_and_compute(tmp_path: Path, capsys) -> None:
    sample = tmp_path / "sample"
    assert main(["sample", "--out", str(sample)]) == 0
    capsys.readouterr()

    common = [
        str(sample / "worksheet.csv"),
        "--rates",
        str(sample / "rates.csv"),
        "--receipts",
        str(sample / "receipts.csv"),
        "--quarter",
        "2026-Q4",
    ]

    assert main(["check", *common]) == 0
    checked = capsys.readouterr().out
    assert "OK with" in checked
    assert "receipt gap" in checked

    report_dir = tmp_path / "reports"
    assert main(["compute", *common, "--out", str(report_dir)]) == 0
    computed = capsys.readouterr().out
    assert "Wrote:" in computed
    assert (report_dir / "ifta-summary.csv").exists()
    assert (report_dir / "ifta-summary.md").exists()


def test_compute_writes_both_outputs(tmp_path: Path, capsys) -> None:
    worksheet, rates, receipts = _inputs(tmp_path)
    out = tmp_path / "out"

    assert _run_compute(worksheet, rates, receipts, out) == 0
    captured = capsys.readouterr()
    assert "IFTA worksheet - 2026-Q4" in captured.out
    assert "Net tax amount: -$0.50" in captured.out
    assert (out / "ifta-summary.csv").exists()
    assert (out / "ifta-summary.md").exists()


def test_compute_can_write_only_csv(tmp_path: Path, capsys) -> None:
    worksheet, rates, receipts = _inputs(tmp_path)
    out = tmp_path / "out"

    assert (
        main(
            [
                "compute",
                str(worksheet),
                "--rates",
                str(rates),
                "--receipts",
                str(receipts),
                "--out",
                str(out),
                "--format",
                "csv",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (out / "ifta-summary.csv").exists()
    assert not (out / "ifta-summary.md").exists()


def test_check_reports_clean_worksheet(tmp_path: Path, capsys) -> None:
    worksheet, rates, receipts = _inputs(tmp_path)

    assert (
        main(
            [
                "check",
                str(worksheet),
                "--rates",
                str(rates),
                "--receipts",
                str(receipts),
            ]
        )
        == 0
    )
    assert "OK: no validation issues found." in capsys.readouterr().out


def test_check_returns_one_for_missing_rate(tmp_path: Path, capsys) -> None:
    worksheet, rates, receipts = _inputs(tmp_path)
    rates.write_text("jurisdiction,rate\nIN,0.30\n", encoding="utf-8")

    assert (
        main(
            [
                "check",
                str(worksheet),
                "--rates",
                str(rates),
                "--receipts",
                str(receipts),
            ]
        )
        == 1
    )
    assert "missing rate for IL" in capsys.readouterr().out


def test_compute_refuses_to_write_when_rate_is_missing(tmp_path: Path, capsys) -> None:
    worksheet, rates, receipts = _inputs(tmp_path)
    rates.write_text("jurisdiction,rate\nIN,0.30\n", encoding="utf-8")
    out = tmp_path / "out"

    assert _run_compute(worksheet, rates, receipts, out) == 2
    captured = capsys.readouterr()
    assert "No files written." in captured.err
    assert not (out / "ifta-summary.csv").exists()
    assert not (out / "ifta-summary.md").exists()


def test_bad_worksheet_returns_two(tmp_path: Path, capsys) -> None:
    worksheet, rates, receipts = _inputs(tmp_path)
    worksheet.write_text("jurisdiction,miles,gallons\nIN,oops,1\n", encoding="utf-8")

    assert _run_compute(worksheet, rates, receipts, tmp_path / "out") == 2
    assert "not a number" in capsys.readouterr().err


def test_explain_prints_local_explanation(tmp_path: Path, capsys) -> None:
    worksheet, rates, receipts = _inputs(tmp_path)

    assert (
        main(
            [
                "explain",
                str(worksheet),
                "--rates",
                str(rates),
                "--receipts",
                str(receipts),
                "--quarter",
                "2026-Q4",
            ]
        )
        == 0
    )
    text = capsys.readouterr().out
    assert "Plain-English summary for 2026-Q4" in text
    assert "Not tax advice" in text


def test_explain_uses_llm_when_requested(
    tmp_path: Path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    worksheet, rates, receipts = _inputs(tmp_path)
    calls: dict[str, object] = {}

    def fake_chat(prompt, *, base_url=None, model=None):
        calls["prompt"] = prompt
        calls["base_url"] = base_url
        calls["model"] = model
        return "Endpoint answer."

    monkeypatch.setattr("ifta_worksheet.cli.chat", fake_chat)

    assert (
        main(
            [
                "explain",
                str(worksheet),
                "--rates",
                str(rates),
                "--receipts",
                str(receipts),
                "--quarter",
                "2026-Q4",
                "--llm",
                "--base-url",
                "http://example.test/v1",
                "--model",
                "tiny",
            ]
        )
        == 0
    )
    text = capsys.readouterr().out
    assert "LLM explanation:" in text
    assert "Endpoint answer." in text
    assert calls["base_url"] == "http://example.test/v1"
    assert calls["model"] == "tiny"
    assert "Quarter: 2026-Q4" in calls["prompt"]


def test_explain_falls_back_when_llm_fails(
    tmp_path: Path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    worksheet, rates, receipts = _inputs(tmp_path)

    def fake_chat(prompt, *, base_url=None, model=None):
        raise LLMError("offline for test")

    monkeypatch.setattr("ifta_worksheet.cli.chat", fake_chat)

    assert (
        main(
            [
                "explain",
                str(worksheet),
                "--rates",
                str(rates),
                "--receipts",
                str(receipts),
                "--llm",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert "Plain-English summary" in captured.out
    assert "warning: offline for test" in captured.err
    assert "Falling back" in captured.err


def test_version_exits_zero(capsys) -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["--version"])

    assert excinfo.value.code == 0
    assert "ifta-worksheet 1.0.0" in capsys.readouterr().out
