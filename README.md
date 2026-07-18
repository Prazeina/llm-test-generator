# LLM Test Generator

A local LangGraph-powered QA assistant that turns product requirements into reviewed
test plans and starter Playwright specs.

The project is built around a practical QA workflow:

```text
Requirement -> Scenarios -> Test Cases -> Validation -> Critic Review -> Reports
```

It runs against a local Ollama model, so no API key is required and requirement text
does not leave your machine.

## Demo

Run the password-reset example:

```bash
python generate_tests.py --input examples/password_reset.txt --playwright
```

The command writes timestamped artifacts to `outputs/`:

```text
outputs/<requirement>_<timestamp>.json
outputs/<requirement>_<timestamp>.md
outputs/<requirement>_<timestamp>.spec.ts
```

Checked-in demo artifacts are available without running Ollama:

```text
demo_outputs/password_reset_report.md
demo_outputs/password_reset.json
demo_outputs/password_reset.spec.ts
```

## Architecture

The CLI runs a LangGraph workflow:

```text
START
  |
  v
Planner
  |
  v
Generator
  |
  v
Validator / Repair
  |
  v
Critic
  |
  v
END
```

Each node has a focused responsibility:

| Node | Responsibility |
| --- | --- |
| Planner | Converts the requirement into positive, negative, edge, and security scenarios. |
| Generator | Expands each scenario into a structured test case. |
| Validator / Repair | Detects incomplete cases and regenerates weak structured output once. |
| Critic | Scores coverage and identifies missing areas, weak cases, and recommendations. |

The graph is built in `generate_tests.py` and can also be run directly through
`graph.py`.

## Example Output

The JSON report includes the complete machine-readable result:

```json
{
  "user_story": "As a user, I can reset my password using a link emailed to my registered email address.",
  "scenarios": ["Valid reset link can be used"],
  "test_cases": [
    {
      "title": "Expired reset link cannot be used",
      "type": "security",
      "steps": ["Open an expired reset link", "Submit a new password"],
      "expected": ["The password is not changed", "The user sees an expired-link message"]
    }
  ],
  "repairs": [],
  "critic_review": {
    "coverage_score": 8,
    "missing_areas": ["rate limiting"],
    "weak_cases": [],
    "recommendations": ["Add abuse-case coverage for repeated reset requests"]
  }
}
```

The Markdown report is meant for QA review. It groups cases by type and includes
the critic review.

The Playwright export is intentionally a skeleton: it converts each generated case
into a test block with TODOs, steps, and expected outcomes. This positions the tool
as the planning layer before browser automation.

## Setup

Requirements:

- Python 3.9+
- [Ollama](https://ollama.com) running locally (recent version with structured-output support)
- `llama3.1:8b` pulled locally, or another Ollama model passed via `--model`

Install:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ollama pull llama3.1:8b
```

Start Ollama in another terminal if it is not already running:

```bash
ollama serve
```

## Usage

Generate JSON and Markdown:

```bash
python generate_tests.py --input examples/password_reset.txt
```

Generate JSON, Markdown, and a Playwright skeleton:

```bash
python generate_tests.py --input examples/password_reset.txt --playwright
```

Pass a requirement directly:

```bash
python generate_tests.py --story "As a user, I can upload a profile photo."
```

Write only one format:

```bash
python generate_tests.py --input examples/checkout_payment.txt --format markdown
python generate_tests.py --input examples/mfa_login.txt --format playwright
```

Use a different local model:

```bash
python generate_tests.py --input examples/file_upload.txt --model qwen2.5:7b
```

Write reports to a custom directory:

```bash
python generate_tests.py --input examples/mfa_login.txt --output-dir reports
```

Run the graph directly:

```bash
python graph.py
```

### CLI Options

| Flag | Default | Description |
| --- | --- | --- |
| `--story` | none | Requirement text passed inline (mutually exclusive with `--input`). |
| `--input` | none | Path to a text file containing the requirement. |
| `--model` | `llama3.1:8b` | Ollama model to use. |
| `--output-dir` | `outputs` | Directory for generated reports. |
| `--format` | `both` | Output format: `json`, `markdown`, `playwright`, `both` (JSON + Markdown), or `all`. |
| `--playwright` | off | Also write a Playwright `.spec.ts` skeleton, regardless of `--format`. |

One of `--story` or `--input` is required.

## Repository Layout

| Path | Purpose |
| --- | --- |
| `generate_tests.py` | Agents, LangGraph workflow, CLI, report rendering, and exporters. |
| `graph.py` | Thin direct runner for the same compiled LangGraph app. |
| `examples/` | Requirement examples for quick demos. |
| `demo_outputs/` | Checked-in sample report, JSON, and Playwright skeleton. |
| `requirements.txt` | Python dependencies. |

## Why This Is Useful

This is not trying to replace QA engineers or Playwright. It focuses on the step
before automation: deciding what should be tested.

The useful workflow is:

```text
Product requirement
  -> reviewed QA test plan
  -> coverage gaps
  -> starter automation spec
```

That makes it useful during ticket refinement, QA planning, and early automation
setup.

## Roadmap

- Add a human approval gate between scenario planning and test generation.
- Add a critic-driven repair loop for weak but structurally valid cases.
- Add CSV/Jira/Xray export formats.
- Add evals for schema validity, coverage, and report quality.
- Add optional API/OpenAPI-aware test generation.
