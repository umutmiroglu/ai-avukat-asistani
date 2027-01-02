"""Route evidence, never approve releases. No model, network or user data required."""
import json
import os
from pathlib import Path


def route(revision, offline, setup, suite):
    tasks = []
    if not revision or revision.strip().lower() in {"", "unknown"}:
        tasks.append("implementer: identify the tested revision and rerun checks")
    if offline != "success":
        tasks.append("implementer: reproduce offline failure")
    if setup != "success":
        tasks.append("environment owner: resolve installation before interpreting tests")
    elif suite != "success":
        tasks.append("integration tester: inspect suite failure or missing result")
    return dict(revision=revision, offline=offline, setup=setup, suite=suite,
                actions=tasks or ["independent reviewer: verify diff at this revision"],
                technical_status="blocked" if tasks else "review_requested",
                legal_status="not_assessed", release_approved=False)


if __name__ == "__main__":
    evidence = route(*(os.environ.get(k, "unknown") for k in
                       ("GITHUB_SHA", "OFFLINE", "SETUP", "SUITE")))
    report = json.dumps(evidence, indent=2)
    print(report)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf8") as summary:
            summary.write("## Review handoff\n\n```json\n" + report + "\n```\n")
    raise SystemExit(int(evidence["technical_status"] == "blocked"))
