"""LangGraph orchestration of the agentic test generator.

Wraps the plan/generate/critique agents (from generate_tests.py) into a graph:
    START -> planner -> generator -> critic -> END
A shared State dict carries data between the nodes.

Run (venv active, Ollama running):
    python graph.py
"""

from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from generate_tests import plan, generate, critique


# 1. STATE — the shared data that flows through every node.
class State(TypedDict):
    user_story: str
    scenarios: list
    cases: list
    issues: list


# 2. NODES — each takes the state, does its work, and returns ONLY the keys it updates.
#    They just call the agent functions we already wrote.
def planner_node(state: State):
    return {"scenarios": plan(state["user_story"])}


def generator_node(state: State):
    cases = []
    for s in state["scenarios"]:
        scenario_text = s["name"] if isinstance(s, dict) and "name" in s else s
        cases.append(generate(scenario_text, state["user_story"]))
    return {"cases": cases}


def critic_node(state: State):
    return {"issues": critique(state["cases"], state["user_story"])}


# 3. BUILD THE GRAPH — register nodes, then wire the flow with edges.
builder = StateGraph(State)
builder.add_node("planner", planner_node)
builder.add_node("generator", generator_node)
builder.add_node("critic", critic_node)

builder.add_edge(START, "planner")
builder.add_edge("planner", "generator")
builder.add_edge("generator", "critic")
builder.add_edge("critic", END)

app = builder.compile()


# 4. RUN — invoke with the initial state; get back the final state with everything filled in.
if __name__ == "__main__":
    user_story = "As a user, I can reset my password via a link emailed to me."
    result = app.invoke({"user_story": user_story})

    print(f"PLANNER: {len(result['scenarios'])} scenarios")
    print(f"GENERATOR: {len(result['cases'])} test cases")
    for c in result["cases"]:
        print(f"  - [{c['type']}] {c['title']}")
    print(f"\nCRITIC: {len(result['issues'])} issues")
    for i in result["issues"]:
        print(f"  - {i}")
