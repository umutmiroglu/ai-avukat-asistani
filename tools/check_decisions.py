"""Run from repository root. One JSON handoff for the implementer and reviewer."""
import json
import subprocess
import sys

checks = {
    "compile": [sys.executable, "-m", "py_compile", "moduller/computable_law/api_computable_law.py"],
    "decision_inputs": [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_decision_inputs.py", "-v"],
    "existing_tests": [sys.executable, "-m", "pytest", "-q", "tests/test_computable_law.py", "-k", "TestDavaGec or TestJsonHelpers"],
}
report = {}
for name, command in checks.items():
    try:
        run = subprocess.run(command, capture_output=True, text=True, timeout=120)
        log = run.stdout + run.stderr
        passed = run.returncode == 0
        if name == "decision_inputs":
            passed = passed and "Ran 3 tests" in log
        if name == "existing_tests":
            passed = passed and "8 passed" in log and "skipped" not in log
        report[name] = dict(command=command, passed=passed, evidence=log[-1200:])
    except (OSError, subprocess.TimeoutExpired) as err:
        report[name] = dict(command=command, passed=False, evidence=str(err))
ok = all(row["passed"] for row in report.values())
print(json.dumps(dict(checks=report, next_role="independent_reviewer" if ok else "implementer",
                      legal_validation="not_assessed"), indent=2))
sys.exit(0 if ok else 1)
