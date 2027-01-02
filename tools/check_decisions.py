"""Run from repo root. A passing offline check never approves a release."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

parser = argparse.ArgumentParser()
parser.add_argument("--offline", action="store_true", help="Only run dependency-free checks")
args = parser.parse_args()
files = ["moduller/computable_law/decision.py", "moduller/computable_law/api_computable_law.py",
         "tests/test_decision_inputs.py", "tests/test_computable_law.py", "tools/check_decisions.py"]


def snapshot():
    return {p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in files}


before = snapshot()
checks = {
    "compile": ["py_compile", *files],
    "decision_inputs": ["unittest", "discover", "-s", "tests", "-p", "test_decision_inputs.py", "-v"],
}
if not args.offline:
    checks["api_helpers"] = ["pytest", "-q", files[3], "-k", "TestDavaGec or TestJsonHelpers"]

report = {}
for name, params in checks.items():
    command = [sys.executable, "-m", *params]
    try:
        run = subprocess.run(command, capture_output=True, text=True, timeout=120)
        log = run.stdout + run.stderr
        passed = run.returncode == 0
        if name == "decision_inputs":
            passed = passed and "Ran 3 tests" in log and "skipped" not in log
        if name == "api_helpers":
            passed = passed and "8 passed" in log and "skipped" not in log
        report[name] = dict(command=command, passed=passed, evidence=log[-1200:])
    except (OSError, subprocess.TimeoutExpired) as err:
        report[name] = dict(command=command, passed=False, evidence=str(err))

stable = before == snapshot()
failed = [name for name, row in report.items() if not row["passed"]]
ok = stable and not failed
role = "implementer"
if ok:
    role = "integration_tester" if args.offline else "independent_reviewer"
print(json.dumps(dict(checks=report, failed=failed, next_role=role, files=before,
                      unchanged=stable, scope="offline" if args.offline else "decision_helpers",
                      legal_validation="not_assessed", release_approved=False), indent=2))
sys.exit(0 if ok else 1)
