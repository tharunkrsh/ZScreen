"""End-to-end run of the CLI on cached sample data, with no network."""

import json
from pathlib import Path

from click.testing import CliRunner

from conftest import acme
from zscreen.cli import main


def _seed(root: Path):
    raw = root / "data" / "raw"
    (raw / "companyfacts").mkdir(parents=True)
    (raw / "submissions").mkdir(parents=True)
    (raw / "companyfacts" / f"{1234:010d}.json").write_text(json.dumps(acme()))
    (raw / "submissions" / f"{1234:010d}.json").write_text(json.dumps({"sic": "3711"}))
    (root / "data" / "universe.csv").write_text(
        "ticker,name,sector,sub_industry,cik\n"
        "ACME,Acme Corp,Industrials,Machinery,1234\n"
        "GONE,Gone Inc,Industrials,Machinery,999\n"
        "BANK,Big Bank,Financials,Banks,555\n"
    )
    (root / "data" / "known_names.csv").write_text(
        "ticker,cik,name,group,expected,as_of,note\nACME,1234,Acme Corp,strong,Safe,2024-06-01,\n"
    )


def test_run_offline_writes_report(tmp_path, monkeypatch):
    runner = CliRunner()
    monkeypatch.chdir(tmp_path)
    _seed(Path("."))
    result = runner.invoke(main, ["run", "--offline", "--no-prices", "--as-of", "2024-06-01"])
    assert result.exit_code == 0, result.output
    assert "Scored 1/2" in result.output
    md = Path("output/report.md").read_text()
    assert "50.0% coverage" in md
    assert "GONE" in md and "not cached and offline" in md  # excluded with a reason
    assert "Out of scope by design (1 companies)" in md
    assert "1 of 1 landed where expected" in md
    assert Path("output/scores.csv").exists()


def test_company_command_offline(tmp_path, monkeypatch):
    runner = CliRunner()
    monkeypatch.chdir(tmp_path)
    _seed(Path("."))
    result = runner.invoke(
        main, ["company", "ACME", "--cik", "1234", "--offline", "--no-prices", "--as-of", "2024-06-01"]
    )
    assert result.exit_code == 0, result.output
    assert "LiabilitiesAndStockholdersEquity - StockholdersEquity" in result.output
    assert "Primary: Z -> Safe" in result.output
