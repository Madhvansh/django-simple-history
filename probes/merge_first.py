"""Merge the recommended pull requests one after another, then test the result.

Also reports which other pull requests collide with each other.
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("CASE", "merge-first")

import probe  # noqa: E402

ORDER = [1678, 1670, 1664, 1635, 1668, 1653, 1434, 1654, 1646, 1601, 1673]
PAIRS = [(1666, 1654), (1672, 1661), (1645, 1664), (1645, 1601), (1666, 1672)]

database = os.environ["DB"]
results = {"order": ORDER, "database": database, "merges": {}}

probe.sh(
    ["git", "clone", "-q", probe.UPSTREAM, str(probe.REPO)], cwd=probe.ROOT, check=True
)
probe.git("config", "user.name", "triage")
probe.git("config", "user.email", "triage@example.invalid")
probe.git("checkout", "-q", "--detach", probe.BASE)

for pr in ORDER:
    ok, conflicts = probe.merge(pr)
    results["merges"][pr] = {"ok": ok, "conflicts": conflicts}

python = sys.executable
packages = ["-r", "requirements/test.txt", "Django>=6.1,<6.2", "-e", "."]
if database == "postgres":
    packages += ["-r", "requirements/postgres.txt"]
elif database in ("mysql", "mariadb"):
    packages += ["-r", "requirements/mysql.txt"]
probe.sh([python, "-m", "pip", "install", "-q", *packages], check=True)
code, text = probe.sh(
    [python, "runtests.py", "--database", database], log="suite.log", timeout=1200
)
results["suite"] = {
    "exit": code,
    "summary": [
        line
        for line in text.splitlines()
        if line.startswith(("Ran ", "OK", "FAILED", "FAIL:", "ERROR:"))
    ],
}

if database == "sqlite3":
    results["pairs"] = {}
    for first, second in PAIRS:
        probe.reset()
        probe.merge(first)
        ok, conflicts = probe.merge(second)
        results["pairs"][f"{first} then {second}"] = conflicts or "no conflict"

(probe.OUT / "result.json").write_text(json.dumps(results, indent=1))
lines = [f"## Merge-first set on {database}", ""]
for pr, state in results["merges"].items():
    note = "merged" if state["ok"] else "NOT merged"
    if state["conflicts"]:
        note += f" (conflict in {', '.join(state['conflicts'])})"
    lines.append(f"- #{pr}: {note}")
lines.append(f"\nSuite exit {code}: " + " / ".join(results["suite"]["summary"]))
for pair, state in results.get("pairs", {}).items():
    lines.append(f"- {pair}: {state}")
text = "\n".join(lines) + "\n"
with open(os.environ.get("GITHUB_STEP_SUMMARY", probe.OUT / "summary.md"), "a") as fh:
    fh.write(text)
print(text)
sys.exit(1 if code else 0)
