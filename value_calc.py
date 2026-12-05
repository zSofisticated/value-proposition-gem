"""
Value chain calculator — turns a buyer's own numbers into conservative /
expected / optimistic value figures, with every assumption labelled.

No AI involved: language models are unreliable at arithmetic, so the money
figures are calculated here and handed to the prompt as fixed facts.

Input format (JSON):

{
  "currency": "EUR",
  "chains": [
    {
      "persona": "COO",
      "capability": "Live line monitoring",
      "outcome": "Less unplanned downtime",
      "metric": "Downtime cost avoided per year",
      "formula": "downtime_hours_per_year * reduction_pct / 100 * cost_per_downtime_hour",
      "inputs": {
        "downtime_hours_per_year": {"value": 240, "source": "Customer maintenance log", "confirmed": true},
        "reduction_pct": {"low": 10, "expected": 20, "high": 30, "source": "Pilot at plant A", "confirmed": true},
        "cost_per_downtime_hour": {"value": 4000, "source": "ASSUMPTION", "confirmed": false}
      }
    }
  ]
}

Each input has either a single "value" or "low" / "expected" / "high".
Formulas may use + - * / ( ), numbers and the input names. Nothing else.

Author: Zsofia Raffa — https://zsofisticated.com  (MIT License)
"""

from __future__ import annotations

import ast
import json
import operator
from dataclasses import dataclass, field
from pathlib import Path

SCENARIOS = ("low", "expected", "high")

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


class FormulaError(ValueError):
    """Raised when a formula is invalid or uses something other than arithmetic."""


def _check_formula(formula: str, allowed_names: set[str]) -> ast.Expression:
    try:
        tree = ast.parse(formula, mode="eval")
    except SyntaxError as exc:
        raise FormulaError(f"Formula is not valid arithmetic: {formula!r}") from exc

    for node in ast.walk(tree):
        if isinstance(node, (ast.Expression, ast.Load)):
            continue
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            continue
        if isinstance(node, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            continue
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            continue
        if isinstance(node, ast.USub):
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
                and not isinstance(node.value, bool):
            continue
        if isinstance(node, ast.Name):
            if node.id not in allowed_names:
                raise FormulaError(f"Formula uses '{node.id}', which is not one of the inputs: "
                                   f"{', '.join(sorted(allowed_names)) or '(none)'}")
            continue
        raise FormulaError(f"Only + - * / ( ), numbers and input names are allowed in formulas "
                           f"(found {type(node).__name__} in {formula!r})")
    return tree


def _eval(node: ast.AST, values: dict[str, float]) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body, values)
    if isinstance(node, ast.Constant):
        return float(node.value)
    if isinstance(node, ast.Name):
        return float(values[node.id])
    if isinstance(node, ast.UnaryOp):
        return -_eval(node.operand, values)
    if isinstance(node, ast.BinOp):
        left, right = _eval(node.left, values), _eval(node.right, values)
        if isinstance(node.op, ast.Div) and right == 0:
            raise FormulaError("Division by zero in formula")
        return _OPS[type(node.op)](left, right)
    raise FormulaError(f"Unsupported expression: {type(node).__name__}")  # pragma: no cover


@dataclass
class InputValue:
    name: str
    low: float
    expected: float
    high: float
    source: str = ""
    confirmed: bool = False

    @property
    def is_range(self) -> bool:
        return not (self.low == self.expected == self.high)

    @classmethod
    def from_dict(cls, name: str, d: dict) -> "InputValue":
        if not isinstance(d, dict):
            d = {"value": d}
        if "value" in d:
            v = float(d["value"])
            low = expected = high = v
        else:
            missing = [s for s in SCENARIOS if s not in d]
            if missing:
                raise ValueError(f"Input '{name}' needs either 'value' or all of low/expected/high "
                                 f"(missing: {', '.join(missing)})")
            low, expected, high = (float(d[s]) for s in SCENARIOS)
        if not low <= expected <= high:
            raise ValueError(f"Input '{name}': expected low <= expected <= high, "
                             f"got {low}, {expected}, {high}")
        source = str(d.get("source", "")).strip()
        confirmed = bool(d.get("confirmed", False)) and source.upper() != "ASSUMPTION"
        return cls(name, low, expected, high, source, confirmed)

    def get(self, scenario: str) -> float:
        return getattr(self, scenario)


@dataclass
class ChainResult:
    persona: str
    capability: str
    outcome: str
    metric: str
    formula: str
    inputs: list[InputValue]
    low: float
    expected: float
    high: float
    unit: str = ""

    @property
    def assumptions(self) -> list[InputValue]:
        return [i for i in self.inputs if not i.confirmed]

    @property
    def confidence(self) -> str:
        if not self.inputs:
            return "n/a"
        share = 1 - len(self.assumptions) / len(self.inputs)
        if share == 1:
            return "High — all inputs confirmed"
        if share >= 0.5:
            return "Medium — some inputs are assumptions"
        return "Low — mostly assumptions, confirm before using externally"


@dataclass
class CalculationReport:
    currency: str
    chains: list[ChainResult] = field(default_factory=list)

    def to_markdown(self) -> str:
        cur = self.currency
        lines = ["## Verified value calculations", "",
                 f"*Calculated in code from the inputs provided. Currency: {cur}. "
                 "Conservative = every range at its low end; optimistic = every range at its high end.*", ""]
        for i, c in enumerate(self.chains, 1):
            unit = c.unit or cur
            lines += [f"### {i}. {c.persona} — {c.metric}",
                      f"**Chain:** {c.capability} → {c.outcome} → {c.metric}",
                      f"**Formula:** `{c.formula}`", "",
                      "| Scenario | Value |", "|---|---|",
                      f"| Conservative | {fmt(c.low, unit)} |",
                      f"| Expected | {fmt(c.expected, unit)} |",
                      f"| Optimistic | {fmt(c.high, unit)} |", "",
                      "| Input | Value | Source | Status |", "|---|---|---|---|"]
            for inp in c.inputs:
                val = (f"{num(inp.low)} / {num(inp.expected)} / {num(inp.high)}"
                       if inp.is_range else num(inp.expected))
                status = "Confirmed" if inp.confirmed else "ASSUMPTION — confirm"
                lines.append(f"| {inp.name} | {val} | {inp.source or '—'} | {status} |")
            lines += ["", f"**Confidence:** {c.confidence}", ""]
        return "\n".join(lines)

    def to_prompt_block(self) -> str:
        """Compact text block to hand to the model as fixed facts."""
        out = ["VERIFIED CALCULATIONS (computed in code — use these exact figures, do not "
               "recalculate, round only to make them readable, and keep every ASSUMPTION label):"]
        for c in self.chains:
            unit = c.unit or self.currency
            out.append(f"- Persona: {c.persona} | Chain: {c.capability} → {c.outcome} → {c.metric} | "
                       f"Conservative {fmt(c.low, unit)}, expected {fmt(c.expected, unit)}, "
                       f"optimistic {fmt(c.high, unit)} | Formula: {c.formula}")
            for inp in c.inputs:
                tag = "confirmed" if inp.confirmed else "ASSUMPTION — confirm"
                rng = (f"{num(inp.low)}/{num(inp.expected)}/{num(inp.high)}" if inp.is_range
                       else num(inp.expected))
                out.append(f"    · {inp.name} = {rng} ({tag}; source: {inp.source or 'none given'})")
        return "\n".join(out)


def num(x: float) -> str:
    return f"{x:,.0f}" if abs(x) >= 100 or float(x).is_integer() else f"{x:,.2f}"


def fmt(x: float, unit: str) -> str:
    return f"{num(x)} {unit}".strip()


def calculate_chain(chain: dict) -> ChainResult:
    for key in ("persona", "formula", "inputs"):
        if key not in chain:
            raise ValueError(f"Each chain needs '{key}'")
    inputs = [InputValue.from_dict(n, d) for n, d in chain["inputs"].items()]
    tree = _check_formula(chain["formula"], {i.name for i in inputs})
    results = {}
    for s in SCENARIOS:
        results[s] = _eval(tree, {i.name: i.get(s) for i in inputs})
    low, high = min(results.values()), max(results.values())
    return ChainResult(
        persona=chain["persona"],
        capability=chain.get("capability", ""),
        outcome=chain.get("outcome", ""),
        metric=chain.get("metric", "Value"),
        formula=chain["formula"],
        inputs=inputs,
        low=low, expected=results["expected"], high=high,
        unit=chain.get("unit", ""),
    )


def calculate(data: dict) -> CalculationReport:
    report = CalculationReport(currency=data.get("currency", "EUR"))
    for chain in data.get("chains", []):
        report.chains.append(calculate_chain(chain))
    return report


def load(path: str | Path) -> CalculationReport:
    return calculate(json.loads(Path(path).read_text(encoding="utf-8")))
