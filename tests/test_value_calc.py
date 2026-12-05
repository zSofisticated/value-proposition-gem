import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import value_calc  # noqa: E402
import vp_builder  # noqa: E402


def chain(formula, **inputs):
    return {"persona": "Test", "formula": formula, "inputs": inputs}


def test_single_values_give_flat_scenarios():
    r = value_calc.calculate_chain(chain("a * b", a={"value": 3, "confirmed": True, "source": "x"},
                                         b={"value": 4, "confirmed": True, "source": "y"}))
    assert (r.low, r.expected, r.high) == (12, 12, 12)
    assert r.assumptions == []
    assert r.confidence.startswith("High")


def test_ranges_produce_low_expected_high():
    r = value_calc.calculate_chain(chain("hours * rate",
                                         hours={"low": 1, "expected": 2, "high": 3},
                                         rate={"value": 100}))
    assert (r.low, r.expected, r.high) == (100, 200, 300)


def test_subtraction_still_orders_low_and_high():
    r = value_calc.calculate_chain(chain("before - after",
                                         before={"value": 10},
                                         after={"low": 2, "expected": 4, "high": 6}))
    assert r.low == 4 and r.high == 8 and r.expected == 6


def test_assumption_source_is_never_confirmed():
    r = value_calc.calculate_chain(chain("a", a={"value": 1, "source": "ASSUMPTION", "confirmed": True}))
    assert len(r.assumptions) == 1
    assert r.confidence.startswith("Low")


@pytest.mark.parametrize("formula", [
    "__import__('os').system('echo hi')",
    "a ** 2",
    "a.real",
    "[a]",
    "unknown * 2",
    "a +",
])
def test_unsafe_or_invalid_formulas_are_rejected(formula):
    with pytest.raises(value_calc.FormulaError):
        value_calc.calculate_chain(chain(formula, a={"value": 2}))


def test_division_by_zero_is_reported():
    with pytest.raises(value_calc.FormulaError):
        value_calc.calculate_chain(chain("a / b", a={"value": 1}, b={"value": 0}))


def test_incomplete_range_is_rejected():
    with pytest.raises(ValueError):
        value_calc.calculate_chain(chain("a", a={"low": 1, "high": 2}))


def test_unordered_range_is_rejected():
    with pytest.raises(ValueError):
        value_calc.calculate_chain(chain("a", a={"low": 5, "expected": 2, "high": 9}))


def test_sample_numbers_file_matches_documented_results():
    report = value_calc.load(ROOT / "examples" / "sample-numbers.json")
    got = [(c.low, c.expected, c.high) for c in report.chains]
    assert got == [(96000, 192000, 288000), (107640, 179400, 215280), (16500, 22000, 33000)]


def test_prompt_block_keeps_assumption_labels():
    report = value_calc.load(ROOT / "examples" / "sample-numbers.json")
    block = report.to_prompt_block()
    assert block.startswith("VERIFIED CALCULATIONS")
    assert block.count("ASSUMPTION — confirm") == 3


def test_system_prompt_loads_from_gem_file():
    prompt = vp_builder.load_system_prompt()
    assert prompt.startswith("You are the Value Proposition Builder")
    assert "VERIFIED CALCULATIONS" in prompt
    assert "OUTPUT FORMAT" in prompt


def test_web_demo_embeds_the_same_prompt():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    prompt = vp_builder.load_system_prompt()
    assert json.dumps(prompt, ensure_ascii=False) in html, \
        "web/index.html is out of date — run: python scripts/sync_web_prompt.py"


def test_calc_command_runs_without_api_key(capsys, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    vp_builder.main(["calc", "--numbers", str(ROOT / "examples" / "sample-numbers.json")])
    out = capsys.readouterr().out
    assert "192,000 EUR" in out


def test_build_sends_brief_and_verified_numbers(tmp_path, monkeypatch):
    sent = {}

    def fake_ask(client, system, messages, model, max_tokens=8000):
        sent.update(system=system, messages=messages, model=model)
        return "## Value Proposition Cards\n(model output)"

    monkeypatch.setattr(vp_builder, "_client", lambda: object())
    monkeypatch.setattr(vp_builder, "ask", fake_ask)
    out = tmp_path / "out.md"
    vp_builder.main(["build", "--brief", str(ROOT / "examples" / "sample-brief.md"),
                     "--numbers", str(ROOT / "examples" / "sample-numbers.json"),
                     "--out", str(out)])
    msg = sent["messages"][0]["content"]
    assert msg.startswith("Work in one pass")
    assert "Linewise" in msg and "VERIFIED CALCULATIONS" in msg
    saved = out.read_text(encoding="utf-8")
    assert saved.startswith("## Value Proposition Cards")
    assert "## Verified value calculations" in saved
