"""Run the LangGraph workflow directly.

The main CLI in generate_tests.py uses this same compiled graph. This file is a
small convenience entry point for people who want to inspect or run the graph
without report-writing options.

Run:
    python graph.py
"""

from generate_tests import get_app


if __name__ == "__main__":
    user_story = "As a user, I can reset my password via a link emailed to me."
    app = get_app()
    result = app.invoke({"user_story": user_story})

    print(f"\nFINAL: {len(result['scenarios'])} scenarios")
    print(f"FINAL: {len(result['test_cases'])} test cases")
    print(f"FINAL: {len(result.get('repairs', []))} repaired cases")

    critic_review = result["critic_review"]
    print(f"FINAL: {critic_review['coverage_score']}/10 coverage")
    print(f"Missing areas: {len(critic_review['missing_areas'])}")
    for item in critic_review["missing_areas"]:
        print(f"  - {item}")
    print(f"Weak cases: {len(critic_review['weak_cases'])}")
    for item in critic_review["weak_cases"]:
        print(f"  - {item['title']}: {item['issue']}")
