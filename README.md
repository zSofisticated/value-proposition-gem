# Value Proposition Builder — Persona & Partner

Turns a positioning statement into **specific, quantified, proof-backed value propositions** — one for each person in the buying group, and, for companies that sell through partners, a **two-sided value proposition**: why the partner should sell you, and what the end customer gets from the partner and you together.

**Live demo:** [zsofisticated.github.io/value-proposition-gem/web](https://zsofisticated.github.io/value-proposition-gem/web/)

**Companion repos:** [positioning-messaging-gem](https://github.com/zSofisticated/positioning-messaging-gem) · [icp-ideal-customer-profile-gem](https://github.com/zSofisticated/icp-ideal-customer-profile-gem) · [cold-outreach-personalizer](https://github.com/zSofisticated/cold-outreach-personalizer) · [linkedin-content-scorer](https://github.com/zSofisticated/linkedin-content-scorer)

---

## Why it exists

Positioning answers *"why us, in this market?"* — one statement per segment. But nobody buys at segment level. The CFO, the plant manager and the IT lead each read the same statement and ask a different question: *"what does it do for me, in my numbers?"*

Most value propositions fail in one of three ways:

1. **One message for everyone** — the CFO gets features, the engineer gets ROI slogans.
2. **Adjectives instead of numbers** — "faster", "easier", "more efficient", with nothing a buyer can put in a business case.
3. **The partner is forgotten** — in partner-led markets the first buyer is the partner. If they can't see what's in it for their business, the customer message never gets delivered.

This tool fixes all three.

## How it works

| Step | What happens |
|---|---|
| 1. Inputs and mode | Checks your positioning and ICP, and whether you sell direct, through partners, or both |
| 2. Buying group | Maps 3–5 roles: what each is measured on and why they'd say no |
| 3. Persona discovery | Job, pain, gain, trigger and objection — one persona at a time |
| 4. Value chains | Capability → operational outcome → business metric → money, using only your numbers |
| 5. Partner value | Partner economics, partner cost, joint value, and the enablement partners need |
| 6. Value proposition cards | Headline, three bullets with proof, quantified outcome, why now, objection handling |
| 7. Tests | Seven pass/fail tests, including a "swap test" that catches generic headlines |
| 8. Channel-ready copy | LinkedIn hook, cold email angle, sales slide, landing page — plus partner recruitment copy |

### Why the numbers are calculated in code

Language models are unreliable at arithmetic and tend to invent convincing figures. So the value chains are calculated by [`value_calc.py`](./value_calc.py) (or in the browser, in the web demo) from your own inputs, with conservative / expected / optimistic scenarios. The model receives the results as fixed facts and must keep every **ASSUMPTION** label attached.

## Three ways to use it

| Version | Best for | Setup |
|---|---|---|
| [Gem prompt](./value-proposition-builder-gem.md) | Working interactively in Gemini, Claude or ChatGPT | None — copy, paste |
| [Web demo](https://zsofisticated.github.io/value-proposition-gem/web/) | Workshops and demos; the calculator works without an API key | Paste your Anthropic API key to generate |
| [Python CLI](./vp_builder.py) | Repeatable runs, saving output, partner business-case templates | `pip install -r requirements.txt` |

### Gem prompt
1. Open [`value-proposition-builder-gem.md`](./value-proposition-builder-gem.md) and copy the code block under **System Prompt**.
2. Paste it as the instructions of a Gemini Gem, Claude Project or custom GPT.
3. Paste your positioning and ICP, say whether you sell direct, through partners or both, and list the proof you have.

### Python CLI

```bash
git clone https://github.com/zSofisticated/value-proposition-gem.git
cd value-proposition-gem
pip install -r requirements.txt

# 1. Calculate value chains from your numbers — no AI, no API key
python vp_builder.py calc --numbers examples/sample-numbers.json

# 2. One-shot: brief + numbers in, full value proposition pack out
export ANTHROPIC_API_KEY="your-key-here"
python vp_builder.py build --brief examples/sample-brief.md \
                           --numbers examples/sample-numbers.json \
                           --out value-props.md

# 3. Interactive, one persona at a time (type /save FILE or /quit)
python vp_builder.py chat --brief examples/sample-brief.md
```

Use a different model with `--model` or the `VP_BUILDER_MODEL` environment variable.

### Numbers file

Each value chain has a formula and its inputs. An input is either a single `value` or a `low` / `expected` / `high` range, plus where the number came from. Anything with `"source": "ASSUMPTION"` or `"confirmed": false` is flagged in every output.

```json
{
  "currency": "EUR",
  "chains": [
    {
      "persona": "CFO",
      "capability": "Automatic shift and OEE reports",
      "outcome": "Engineers stop building reports by hand",
      "metric": "Engineering time freed per year",
      "formula": "hours_saved_per_week * engineers * working_weeks * hourly_cost",
      "inputs": {
        "hours_saved_per_week": {"low": 3, "expected": 5, "high": 6, "source": "6-month pilot", "confirmed": true},
        "engineers": {"value": 12, "source": "Customer org chart", "confirmed": true},
        "working_weeks": {"value": 46, "source": "Customer HR", "confirmed": true},
        "hourly_cost": {"value": 65, "source": "ASSUMPTION", "confirmed": false}
      }
    }
  ]
}
```

Formulas accept `+ - * /`, brackets, numbers and the input names — nothing else, so a numbers file can't run code.

## Example

A fictional industrial software company, **Linewise**, sold through system integrators to mid-sized manufacturers:

- Brief: [`examples/sample-brief.md`](./examples/sample-brief.md)
- Numbers: [`examples/sample-numbers.json`](./examples/sample-numbers.json)
- Output: [`examples/sample-output.md`](./examples/sample-output.md) — buying group map, value chains, partner value proposition, three value proposition cards, test scorecard, channel copy and proof gaps

## Where it fits

```
positioning-messaging-gem ─┐
                           ├─► value-proposition-gem ─┬─► cold-outreach-personalizer
icp-ideal-customer-profile ┘                          └─► linkedin-content-scorer
```

Meeting notes from [meeting-intelligence-gem](https://github.com/zSofisticated/meeting-intelligence-gem) feed back in as new proof and confirmed numbers.

## Files

| File | What it is |
|---|---|
| [`value-proposition-builder-gem.md`](./value-proposition-builder-gem.md) | The system prompt — the single source of truth for the CLI and the web demo |
| [`vp_builder.py`](./vp_builder.py) | Command-line tool: `calc`, `build`, `chat` |
| [`value_calc.py`](./value_calc.py) | Value chain calculator with safe formula parsing |
| [`web/index.html`](./web/index.html) | Single-file web demo |
| [`examples/`](./examples) | Sample brief, numbers and output |
| [`tests/`](./tests) | `pip install -r requirements-dev.txt && pytest` |
| [`scripts/sync_web_prompt.py`](./scripts/sync_web_prompt.py) | Copies the prompt into the web demo after you edit it |

---

## About

Built by **Zsofia Raffa** — GTM and AI growth expert with 15+ years of B2B marketing experience across EMEA.
[zsofisticated.com](https://zsofisticated.com) · [LinkedIn](https://www.linkedin.com/in/zsofia-raffa)

*License: MIT — free to fork, adapt, and use.*
