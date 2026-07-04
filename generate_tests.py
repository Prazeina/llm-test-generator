"""Agentic test generator — Phase 3.

Multi-step pipeline: PLANNER -> GENERATOR -> CRITIC (built one agent at a time).
Step 1 here is the PLANNER: turn a requirement into a list of test scenarios.

Run (venv active, Ollama running):
    python generate_tests.py
"""

import json
import os
from datetime import datetime

import ollama

MODEL = "llama3.1:8b"


def _ask_json(prompt, fmt="json"):
    """Send a prompt to the local model, return the parsed JSON.

    Reused by every agent. `fmt` is what we pass to Ollama's `format`:
      - "json"        -> "any valid JSON" (shape not guaranteed)
      - a SCHEMA dict -> "valid JSON matching THIS exact shape" (structured outputs)
    """
    resp = ollama.chat(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        format=fmt,
    )
    return json.loads(resp["message"]["content"])


def _as_list(data):
    """Normalize to a plain list.

    `format="json"` guarantees valid JSON but not the shape — the model often wraps
    an array inside an object, e.g. {"scenarios": [...]}. If we got a dict, grab the
    first value that is a list; if it's already a list, return it as-is.
    """
    if isinstance(data, dict):
        return next((v for v in data.values() if isinstance(v, list)), [])
    return data


def plan(user_story):
    """PLANNER agent: return a list of test SCENARIOS to cover (not full cases yet)."""
    prompt = f"""You are a QA lead. List the test scenarios to cover for the requirement
below include positive, negative, edge, and security angles. Return a JSON array of
short scenario strings (one line each, no full steps yet).

Requirement:
{user_story}"""
    return _as_list(_ask_json(prompt))


# JSON schema for ONE test case. Passed to Ollama so the model MUST return exactly
# this shape — fixes the inconsistent output (capitalized keys / invented schemas)
# we saw from the small model when we only said "return JSON".
TEST_CASE_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        # enum constrains type to EXACTLY these values (fixes "Manual" / casing drift)
        "type": {"type": "string", "enum": ["positive", "negative", "edge", "security"]},
        "steps": {"type": "array", "items": {"type": "string"}},
        "expected": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "type", "steps", "expected"],
}


def generate(scenario, user_story):
    """GENERATOR agent: turn ONE scenario into a detailed test case (a dict)."""
    prompt = f"""You are a QA engineer. Write ONE detailed test case for the scenario below.
type must be one of: positive, negative, edge, security.

Requirement:
{user_story}

Scenario:
{scenario}"""
    return _ask_json(prompt, fmt=TEST_CASE_SCHEMA)


def critique(cases, user_story):
    """CRITIC agent: review the generated cases, return a list of issue strings."""
    prompt = f"""You are a senior QA reviewer. Below are generated test cases for a
requirement. Identify problems: (1) missing scenarios / coverage gaps, and
(2) weak or incomplete cases (e.g. empty steps, vague expected results).
Return a JSON array of short issue strings.

Requirement:
{user_story}

Test cases (JSON):
{json.dumps(cases)}"""
    return _as_list(_ask_json(prompt))


if __name__ == "__main__":
    user_story = "As a user, I can reset my password via a link emailed to me."

    # 1. PLANNER decides WHAT scenarios to test.
    scenarios = plan(user_story)
    print(f"PLANNER produced {len(scenarios)} scenarios.\n")

    # 2. GENERATOR turns each scenario into a full test case (agentic chaining: the planner's output feeds the generator, one scenario at a time).
    cases = []
    for idx, s in enumerate(scenarios):
        # scenarios came back as dicts like {"name": ..., "category": ...}; pass the name if present, otherwise the value itself.
        scenario_text = s["name"] if isinstance(s, dict) and "name" in s else s
        case = generate(scenario_text, user_story)
        cases.append(case)
        # the schema guarantees these keys exist now, so direct access is safe
        print(f"- [{case['type']}] {case['title']}")

    print(f"\nGENERATOR produced {len(cases)} test cases.")

    # 3. CRITIC reviews the generated cases for gaps / weak cases (closes the loop).
    issues = critique(cases, user_story)
    print(f"\nCRITIC found {len(issues)} issues:")
    for issue in issues:
        print(f"  - {issue}")

    # 4. Save everything to a timestamped JSON file (view later; no run overwrites another).
    output = {"user_story": user_story, "test_cases": cases, "critic_issues": issues}
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = os.path.join(os.path.dirname(__file__), f"test_cases_{stamp}.json")
    with open(out_path, "w") as f:
        json.dump(output, f, indent=2)
    print(f"Saved to {out_path}")
