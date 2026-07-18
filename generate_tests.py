"""Agentic test generator.

Pipeline:
    PLANNER -> GENERATOR -> VALIDATOR/REPAIR -> CRITIC -> REPORTS

Run (venv active, Ollama running):
    python generate_tests.py --story "As a user, I can reset my password."
    python generate_tests.py --input examples/password_reset.txt
"""

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from typing import TypedDict

MODEL = "llama3.1:8b"
TEST_TYPES = ["positive", "negative", "edge", "security"]
GRAPH_PATH = "START -> planner -> generator -> validator -> critic -> END"
_APP = None


class State(TypedDict, total=False):
    user_story: str
    scenarios: list
    test_cases: list
    repairs: list
    critic_review: dict


def _ask_json(prompt, fmt="json"):
    """Send a prompt to the local model, return the parsed JSON.

    Reused by every agent. `fmt` is what we pass to Ollama's `format`:
      - "json"        -> "any valid JSON" (shape not guaranteed)
      - a SCHEMA dict -> "valid JSON matching THIS exact shape" (structured outputs)
    """
    import ollama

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


def _slug(text):
    """Make a short filesystem-friendly name from free text."""
    chars = []
    for ch in text.lower():
        if ch.isalnum():
            chars.append(ch)
        elif chars and chars[-1] != "_":
            chars.append("_")
    return "".join(chars).strip("_")[:48] or "test_plan"


def _clean_text(text):
    """Remove common model-added list prefixes before rendering reports."""
    value = str(text).strip()
    value = re.sub(r"^\s*(step|expected result|expected outcome)\s*(\d+)?\s*:\s*", "", value, flags=re.I)
    value = re.sub(r"^\s*\d+[\.)]\s*", "", value)
    return value.strip()


def _clean_list(items):
    return [_clean_text(item) for item in items if str(item).strip()]


def _clean_case(case):
    cleaned = dict(case)
    cleaned["title"] = _clean_text(cleaned.get("title", "Untitled test case"))
    cleaned["steps"] = _clean_list(cleaned.get("steps", []))
    cleaned["expected"] = _clean_list(cleaned.get("expected", []))
    return cleaned


def _report_title(user_story):
    first_line = next((line.strip() for line in user_story.splitlines() if line.strip()), "")
    if re.search(r"\breset\b.*\bpassword\b|\bpassword\b.*\breset\b", first_line, re.I):
        return "Password Reset via Email"
    if re.search(r"\bprofile photo\b|\bupload\b.*\bphoto\b", first_line, re.I):
        return "Profile Photo Upload"
    if re.search(r"\bcheckout\b|\bpayment\b|\bcredit card\b", first_line, re.I):
        return "Checkout Payment"
    if re.search(r"\bmfa\b|\bmulti-factor\b|\bone-time code\b", first_line, re.I):
        return "MFA Login"
    first_line = re.sub(r"^as a[n]?\s+", "", first_line, flags=re.I)
    first_line = re.sub(r"^user,\s+", "", first_line, flags=re.I)
    first_line = re.sub(r"\s+", " ", first_line).strip(" .")
    if len(first_line) > 80:
        first_line = first_line[:77].rstrip() + "..."
    return first_line[:1].upper() + first_line[1:] if first_line else "Generated QA Test Plan"


def _read_story(args):
    if args.input:
        return Path(args.input).read_text().strip()
    if args.story:
        return args.story.strip()
    raise SystemExit("Pass --story or --input.")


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
        "type": {"type": "string", "enum": TEST_TYPES},
        "steps": {"type": "array", "items": {"type": "string"}, "minItems": 1},
        "expected": {"type": "array", "items": {"type": "string"}, "minItems": 1},
    },
    "required": ["title", "type", "steps", "expected"],
}


CRITIC_SCHEMA = {
    "type": "object",
    "properties": {
        "coverage_score": {"type": "integer", "minimum": 1, "maximum": 10},
        "missing_areas": {"type": "array", "items": {"type": "string"}},
        "weak_cases": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "issue": {"type": "string"},
                },
                "required": ["title", "issue"],
            },
        },
        "recommendations": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["coverage_score", "missing_areas", "weak_cases", "recommendations"],
}


def generate(scenario, user_story, repair_note=None):
    """GENERATOR agent: turn ONE scenario into a detailed test case (a dict)."""
    repair = ""
    if repair_note:
        repair = f"\nRepair note: {repair_note}\nReturn a complete replacement case."

    prompt = f"""You are a QA engineer. Write ONE detailed test case for the scenario below.
type must be one of: positive, negative, edge, security.
steps and expected must each contain at least one specific item.
Do not include numbering inside steps or expected values. The renderer will number them.
Do not prefix items with "Step 1", "Expected result", or similar labels.

Requirement:
{user_story}

Scenario:
{scenario}{repair}"""
    return _ask_json(prompt, fmt=TEST_CASE_SCHEMA)


def critique(cases, user_story):
    """CRITIC agent: review generated cases and return structured feedback."""
    prompt = f"""You are a senior QA reviewer. Below are generated test cases for a
requirement. Identify problems: (1) missing scenarios / coverage gaps, and
(2) weak or incomplete cases (e.g. empty steps, vague expected results).
Return structured JSON with:
- coverage_score: integer 1-10
- missing_areas: short strings
- weak_cases: objects with title and issue
- recommendations: short strings

Requirement:
{user_story}

Test cases (JSON):
{json.dumps(cases)}"""
    return _ask_json(prompt, fmt=CRITIC_SCHEMA)


def scenario_text(scenario):
    """Normalize a model-produced scenario to text."""
    if isinstance(scenario, dict):
        return scenario.get("name") or scenario.get("title") or json.dumps(scenario)
    return str(scenario)


def case_problems(case):
    """Return validation problems that should trigger a repair pass."""
    problems = []
    if not isinstance(case, dict):
        return ["case is not an object"]
    if not case.get("title"):
        problems.append("missing title")
    if case.get("type") not in TEST_TYPES:
        problems.append("invalid type")
    if not case.get("steps"):
        problems.append("steps are empty")
    if not case.get("expected"):
        problems.append("expected results are empty")
    return problems


def generate_cases(scenarios, user_story):
    """Generate one test case per scenario."""
    cases = []
    for idx, scenario in enumerate(scenarios, start=1):
        text = scenario_text(scenario)
        case = generate(text, user_story)
        cases.append(case)
        print(f"{idx}. [{case['type']}] {case['title']}")
    return cases


def planner_node(state: State):
    scenarios = plan(state["user_story"])
    print(f"PLANNER produced {len(scenarios)} scenarios.\n")
    return {"scenarios": scenarios}


def generator_node(state: State):
    cases = generate_cases(state["scenarios"], state["user_story"])
    print(f"\nGENERATOR produced {len(cases)} test cases.")
    return {"test_cases": cases, "repairs": []}


def validator_node(state: State):
    repairs = list(state.get("repairs", []))
    cases = []
    for scenario, case in zip(state["scenarios"], state["test_cases"]):
        problems = case_problems(case)
        if problems:
            text = scenario_text(scenario)
            repairs.append({"scenario": text, "problems": problems})
            case = generate(text, state["user_story"], repair_note="; ".join(problems))
        cases.append(case)

    if repairs:
        print(f"VALIDATOR repaired {len(repairs)} incomplete cases.")
    return {"test_cases": cases, "repairs": repairs}


def critic_node(state: State):
    critic_review = critique(state["test_cases"], state["user_story"])
    print(f"\nCRITIC coverage score: {critic_review['coverage_score']}/10")
    print(f"CRITIC missing areas: {len(critic_review['missing_areas'])}")
    print(f"CRITIC weak cases: {len(critic_review['weak_cases'])}")
    return {"critic_review": critic_review}


def build_graph():
    from langgraph.graph import END, START, StateGraph

    builder = StateGraph(State)
    builder.add_node("planner", planner_node)
    builder.add_node("generator", generator_node)
    builder.add_node("validator", validator_node)
    builder.add_node("critic", critic_node)

    builder.add_edge(START, "planner")
    builder.add_edge("planner", "generator")
    builder.add_edge("generator", "validator")
    builder.add_edge("validator", "critic")
    builder.add_edge("critic", END)
    return builder.compile()


def get_app():
    global _APP
    if _APP is None:
        _APP = build_graph()
    return _APP


def render_markdown(result):
    lines = [
        f"# Test Plan: {_report_title(result['user_story'])}",
        "",
        "## Requirement",
        "",
        result["user_story"],
        "",
        "## Scenarios",
        "",
    ]

    for idx, scenario in enumerate(result["scenarios"], start=1):
        lines.append(f"{idx}. {_clean_text(scenario_text(scenario))}")

    lines.extend(["", "## Test Cases", ""])
    for test_type in TEST_TYPES:
        typed_cases = [
            _clean_case(case)
            for case in result["test_cases"]
            if case["type"] == test_type
        ]
        if not typed_cases:
            continue
        lines.extend([f"### {test_type.title()}", ""])
        for case in typed_cases:
            lines.extend([f"#### {case['title']}", "", "**Steps**", ""])
            for idx, step in enumerate(case["steps"], start=1):
                lines.append(f"{idx}. {step}")
            lines.extend(["", "**Expected**", ""])
            for expected in case["expected"]:
                lines.append(f"- {expected}")
            lines.append("")

    critic = result["critic_review"]
    lines.extend(
        [
            "## Critic Review",
            "",
            f"Coverage score: {critic['coverage_score']}/10",
            "",
            "### Missing Areas",
            "",
        ]
    )
    lines.extend([f"- {_clean_text(item)}" for item in critic["missing_areas"]] or ["- None reported"])
    lines.extend(["", "### Weak Cases", ""])
    if critic["weak_cases"]:
        for item in critic["weak_cases"]:
            lines.append(f"- {_clean_text(item['title'])}: {_clean_text(item['issue'])}")
    else:
        lines.append("- None reported")
    lines.extend(["", "### Recommendations", ""])
    lines.extend([f"- {_clean_text(item)}" for item in critic["recommendations"]] or ["- None reported"])

    if result["repairs"]:
        lines.extend(["", "## Repair Pass", ""])
        for repair in result["repairs"]:
            lines.append(
                f"- {repair['scenario']}: regenerated because "
                f"{', '.join(repair['problems'])}"
            )

    return "\n".join(lines) + "\n"


def render_playwright(result):
    lines = [
        "import { test, expect } from '@playwright/test';",
        "",
        f"test.describe('{_report_title(result['user_story'])}', () => {{",
    ]

    for case in result["test_cases"]:
        cleaned = _clean_case(case)
        title = cleaned["title"].replace("'", "\\'")
        lines.extend(
            [
                f"  test('{title}', async ({{ page }}) => {{",
                "    // TODO: Set the app URL and test data for this requirement.",
            ]
        )
        for step in cleaned["steps"]:
            lines.append(f"    // Step: {step}")
        lines.append("")
        for expected in cleaned["expected"]:
            lines.append(f"    // Expect: {expected}")
        lines.extend(
            [
                "    // Example:",
                "    // await page.goto('/');",
                "    // await expect(page).toHaveURL(/.*/);",
                "  });",
                "",
            ]
        )

    lines.append("});")
    return "\n".join(lines) + "\n"


def save_outputs(result, output_dir, fmt, include_playwright=False):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = f"{_slug(result['user_story'])}_{stamp}"
    saved = []

    if fmt in {"json", "both", "all"}:
        path = output_dir / f"{base}.json"
        path.write_text(json.dumps(result, indent=2))
        saved.append(path)

    if fmt in {"markdown", "both", "all"}:
        path = output_dir / f"{base}.md"
        path.write_text(render_markdown(result))
        saved.append(path)

    if include_playwright or fmt in {"playwright", "all"}:
        path = output_dir / f"{base}.spec.ts"
        path.write_text(render_playwright(result))
        saved.append(path)

    return saved


def run_pipeline(user_story):
    """Run the LangGraph workflow and return the final report payload."""
    print("Running LangGraph workflow:")
    print(GRAPH_PATH)
    print()
    result = get_app().invoke({"user_story": user_story})
    return {
        "user_story": result["user_story"],
        "scenarios": result["scenarios"],
        "test_cases": result["test_cases"],
        "repairs": result.get("repairs", []),
        "critic_review": result["critic_review"],
    }


def parse_args():
    parser = argparse.ArgumentParser(description="Generate QA test plans with Ollama.")
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument("--story", help="User story or requirement text.")
    input_group.add_argument("--input", help="Path to a text file containing the requirement.")
    parser.add_argument("--model", default=MODEL, help=f"Ollama model to use. Default: {MODEL}")
    parser.add_argument("--output-dir", default="outputs", help="Directory for reports.")
    parser.add_argument(
        "--format",
        choices=["json", "markdown", "playwright", "both", "all"],
        default="both",
        help="Report format to write.",
    )
    parser.add_argument(
        "--playwright",
        action="store_true",
        help="Also write a Playwright .spec.ts skeleton.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    MODEL = args.model
    user_story = _read_story(args)
    result = run_pipeline(user_story)
    saved_paths = save_outputs(result, args.output_dir, args.format, args.playwright)
    for path in saved_paths:
        print(f"Saved {path}")
