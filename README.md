# LLM Test Generator

Hey 👋  this is a little experiment in agentic workflows. You give it a user story,
it hands you back a bunch of QA test cases. The whole thing runs on a **local** LLM
through [Ollama](https://ollama.com/), so no API keys, no cloud, nothing leaves your machine.

Under the hood it's three agents passing work down a chain:

```
PLANNER  ->  GENERATOR  ->  CRITIC
```

- **Planner** - reads the requirement and jots down the scenarios worth testing
  (positive, negative, edge, security).
- **Generator** - takes each scenario and fleshes it out into a real test case
  (title, type, steps, expected results). We pin it to a JSON schema here, otherwise
  the small model gets creative with its output shape and everything downstream breaks.
- **Critic** - reads the finished cases back and tells you what's missing or weak.

Everything gets dumped to a timestamped JSON file at the end so you can go read it later.

## What you'll need

- Python 3.9+
- [Ollama](https://ollama.com/) running locally (`ollama serve`)
- The model pulled down:
  ```bash
  ollama pull llama3.1:8b
  ```

## Getting set up

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Double-check Ollama is actually running before you kick anything off — if it's not,
you'll just get connection errors.

## Running it

Two ways to run the exact same pipeline — take your pick.

**Just run the script:**

```bash
python generate_tests.py
```

**Or run it through LangGraph:**

Same three agents, but wired into a proper [LangGraph](https://langchain-ai.github.io/langgraph/)
graph (`START -> planner -> generator -> critic -> END`) with shared state flowing between nodes.
Handy if you want to extend the flow later.

```bash
python graph.py
```

Both scripts have an example user story baked in:

> *"As a user, I can reset my password via a link emailed to me."*

Want to test something else? Just edit the `user_story` variable at the bottom of
whichever file you're running. (Yeah, it's hardcoded for now — that's the next thing
to clean up.)

## What you get back

`generate_tests.py` writes to a timestamped file like `test_cases_20260621_192228.json`,
so runs never clobber each other. Inside you'll find the original story, the generated
cases, and whatever the critic flagged:

```json
{
  "user_story": "As a user, I can reset my password via a link emailed to me.",
  "test_cases": [
    {
      "title": "Reset Password via Email - Valid Email with Correct Reset Link",
      "type": "positive",
      "steps": ["..."],
      "expected": ["..."]
    }
  ],
  "critic_issues": ["..."]
}
```

Each case looks like this:

| Field        | What it is                                               |
| ------------ | -------------------------------------------------------- |
| `title`    | Short name for the test                                  |
| `type`     | One of`positive`, `negative`, `edge`, `security` |
| `steps`    | Steps to run, in order                                   |
| `expected` | What should happen / assertions                          |

## Where things live

| File                  | What it does                                                                    |
| --------------------- | ------------------------------------------------------------------------------- |
| `generate_tests.py` | The three agents (`plan`, `generate`, `critique`) + the runnable pipeline |
| `graph.py`          | Same agents, wrapped in a LangGraph flow                                        |
| `requirements.txt`  | Deps                                                                            |
| `test_cases_*.json` | Example output from earlier runs                                                |

## Tweaking the model

Model's set at the top of `generate_tests.py`:

```python
MODEL = "llama3.1:8b"
```

Swap it for anything else you've pulled into Ollama. Bigger models generally give you
tighter test cases, but they're slower — pick your poison.

## Heads up / known rough edges

A few things worth knowing before you dig in:

- The user story is **hardcoded** in both scripts. First candidate for turning into a CLI arg.
- `requirements.txt` lists `anthropic`, but nothing actually imports it right now — it's
  leftover from an earlier iteration. Safe to ignore, or rip it out.
- It's a small local model, so the output quality is... fine, not amazing. The critic
  step helps, but don't expect these cases to be merge-ready without a human pass.
# llm-test-generator
