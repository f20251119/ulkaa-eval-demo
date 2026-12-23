"""Run every test case through the reviewer and score it.

Usage:
    python run_evals.py v1            # rule checks only
    python run_evals.py v2 --judge    # rule checks + LLM judge on the notes to creators
"""
import json
import sys
import time

from llm import ask_json
from reviewer import review

PASS_THRESHOLD = 0.85  # CI fails if fewer than 85% of cases pass

JUDGE_PROMPT = """You grade notes that a brand sends to influencers about their captions.

Caption: {caption}
Problems found: {issues}
Note to creator: {note}

Score the note from 1 to 5:
5 = polite, names each problem, says exactly what to change
3 = polite but vague about what to change
1 = rude, wrong, or unhelpful

Reply in JSON: {{"score": <1-5>, "reason": "<one sentence>"}}"""


def check_case(case: dict, result: dict) -> list[str]:
    """Rule-based checks. Returns a list of failure reasons (empty list = pass)."""
    failures = []
    if result["approved"] != case["expected_approved"]:
        failures.append(f"approved={result['approved']}, expected {case['expected_approved']}")
    missed = set(case["expected_issues"]) - set(result["issues"])
    if missed:
        failures.append(f"missed {sorted(missed)}")
    if case["expected_approved"] and result["issues"]:
        failures.append(f"false alarm {result['issues']}")
    return failures


def main():
    version = sys.argv[1] if len(sys.argv) > 1 else "v1"
    use_judge = "--judge" in sys.argv
    cases = json.load(open("cases.json"))

    rows, passed, judge_scores = [], 0, []
    for case in cases:
        result = review(case["caption"], version)
        failures = check_case(case, result)
        passed += not failures
        status = "PASS" if not failures else "FAIL: " + "; ".join(failures)
        print(f"{case['id']:<22} {status}")
        rows.append((case["id"], status))

        if use_judge and not case["expected_approved"]:
            grade = ask_json(JUDGE_PROMPT.format(
                caption=case["caption"], issues=result["issues"],
                note=result["message_to_creator"]))
            judge_scores.append(grade.get("score", 0))
            print(f"{'':<22} judge: {grade.get('score')}/5 - {grade.get('reason')}")
        time.sleep(4)  # stay under the free tier's requests-per-minute limit

    rate = passed / len(cases)
    false_alarms = sum("false alarm" in status for _, status in rows)
    print(f"\nPrompt {version}: {passed}/{len(cases)} passed ({rate:.0%}), {false_alarms} false alarms")
    if judge_scores:
        print(f"Average judge score for notes: {sum(judge_scores) / len(judge_scores):.1f}/5")

    with open(f"results_{version}.md", "w") as f:
        f.write(f"# Results for prompt {version}\n\n{passed}/{len(cases)} passed ({rate:.0%}), {false_alarms} false alarms\n\n")
        f.write("| Case | Result |\n| --- | --- |\n")
        for case_id, status in rows:
            f.write(f"| {case_id} | {status} |\n")

    sys.exit(0 if rate >= PASS_THRESHOLD else 1)


if __name__ == "__main__":
    main()
