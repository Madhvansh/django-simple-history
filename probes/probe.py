"""Targeted review probes: the same small test on main and on a pull request.

CASE names a directory under probes/cases with test_probe.py and, optionally,
models.py (appended to the test app's models) and case.json.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

UPSTREAM = "https://github.com/django-commons/django-simple-history.git"
BASE = os.environ["BASE_SHA"]
CASE = os.environ["CASE"]

ROOT = Path.cwd()
PROBES = Path(__file__).resolve().parent
CASE_DIR = PROBES / "cases" / CASE
REPO = ROOT / "repo"
OUT = ROOT / "out"
OUT.mkdir(exist_ok=True)
ENV = {
    k: v
    for k, v in os.environ.items()
    if not k.startswith(("GITHUB_", "ACTIONS_", "RUNNER_", "INPUT_"))
}
ENV["PROBE_OUT"] = str(OUT)


def sh(args, cwd=REPO, log="probe.log", timeout=900, check=False):
    try:
        proc = subprocess.run(
            args,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            env=ENV,
        )
        code, text = proc.returncode, proc.stdout.decode(errors="replace")
    except subprocess.TimeoutExpired:
        code, text = 124, "TIMEOUT"
    with open(OUT / log, "a", encoding="utf-8") as fh:
        fh.write(f"$ {' '.join(map(str, args))}\n{text[-20000:]}\n[exit {code}]\n")
    if check and code:
        raise RuntimeError(f"{' '.join(map(str, args))}: {text[-1500:]}")
    return code, text


def git(*args):
    return sh(["git", *args], check=True)[1].strip()


def reset():
    sh(["git", "merge", "--abort"])
    git("reset", "-q", "--hard")
    (REPO / "simple_history/tests/tests/test_zz_probe.py").unlink(missing_ok=True)
    git("checkout", "-q", "--detach", BASE)


def merge(pr, union=()):
    """Merge one PR into HEAD. Return (merged?, conflicting files)."""
    git("fetch", "-q", "origin", f"+refs/pull/{pr}/head:pr{pr}")
    attributes = REPO / ".git" / "info" / "attributes"
    attributes.parent.mkdir(exist_ok=True)
    attributes.write_text("")
    code, _ = sh(["git", "merge", "--no-ff", "--no-edit", f"pr{pr}"])
    if code == 0:
        return True, []
    conflicts = [
        c for c in git("diff", "--name-only", "--diff-filter=U").split("\n") if c
    ]
    git("merge", "--abort")
    allowed = ("CHANGES.rst", "AUTHORS.rst", *union)
    if conflicts and all(c in allowed for c in conflicts):
        attributes.write_text("".join(f"{c} merge=union\n" for c in conflicts))
        code, _ = sh(["git", "merge", "--no-ff", "--no-edit", f"pr{pr}"])
        attributes.write_text("")
        return code == 0, conflicts
    return False, conflicts


def install_case():
    tests = REPO / "simple_history" / "tests"
    if (CASE_DIR / "models.py").exists():
        with open(tests / "models.py", "a", encoding="utf-8") as fh:
            fh.write("\n\n" + (CASE_DIR / "models.py").read_text(encoding="utf-8"))
    (tests / "tests" / "test_zz_probe.py").write_text(
        (CASE_DIR / "test_probe.py").read_text(encoding="utf-8"), encoding="utf-8"
    )


def run_case(python, label):
    install_case()
    out = OUT / f"{label}.json"
    code, text = sh(
        [python, str(PROBES / "run_probe.py"), str(out)], log=f"{label}.log"
    )
    sql = OUT / "sql.txt"
    if sql.exists():
        sql.replace(OUT / f"sql-{label}.txt")
    if out.exists():
        return json.loads(out.read_text(encoding="utf-8"))
    tail = [line for line in text.strip().splitlines() if line][-1:]
    return {"(could not load)": (tail or ["no output"])[0][:300]}


def rewrite(spec):
    """Resolve a conflicting file by hand: main's version plus the given text."""
    for name, extra in spec.items():
        git("checkout", BASE, "--", name)
        with open(REPO / name, "a", encoding="utf-8") as fh:
            fh.write(extra)


def patch(spec):
    for item in spec:
        path = REPO / item["file"]
        text = path.read_text(encoding="utf-8")
        for old, new in item["replace"]:
            if old not in text:
                raise RuntimeError(f"patch text not found: {old!r}")
            text = text.replace(old, new)
        path.write_text(text, encoding="utf-8")


def main():
    sh(["git", "clone", "-q", UPSTREAM, str(REPO)], cwd=ROOT, check=True)
    git("config", "user.name", "triage")
    git("config", "user.email", "triage@example.invalid")
    git("checkout", "-q", "--detach", BASE)
    config = json.loads((CASE_DIR / "case.json").read_text(encoding="utf-8"))

    venv = ROOT / "venv"
    sh([sys.executable, "-m", "venv", str(venv)], cwd=ROOT, check=True)
    python = str(venv / "bin" / "python")
    packages = ["-r", "requirements/test.txt", "Django>=6.1,<6.2", "-e", "."]
    packages += config.get("pip", [])
    sh([python, "-m", "pip", "install", "-q", *packages], check=True)

    results = {}
    if config.get("main", True):
        results["main"] = run_case(python, "main")
    for pr in config["prs"]:
        reset()
        ok, conflicts = merge(pr, union=config.get("union", ()))
        if not ok:
            results[f"PR {pr}"] = {"(merge)": f"conflicts: {', '.join(conflicts)}"}
            continue
        rewrite(config.get("rewrite", {}))
        results[f"PR {pr}"] = run_case(python, f"pr{pr}")
        if str(pr) in config.get("patches", {}):
            reset()
            merge(pr, union=config.get("union", ()))
            patch(config["patches"][str(pr)])
            results[f"PR {pr} + suggested change"] = run_case(python, f"pr{pr}-fixed")
        if config.get("full_suite"):
            reset()
            merge(pr, union=config.get("union", ()))
            rewrite(config.get("rewrite", {}))
            spec = config.get("patches", {}).get(str(pr))
            if spec:
                patch(spec)
            code, text = sh([python, "runtests.py"], log=f"pr{pr}-suite.log")
            summary = [
                line
                for line in text.splitlines()
                if line.startswith(("Ran ", "OK", "FAILED"))
            ]
            label = f"PR {pr} + suggested change" if spec else f"PR {pr}"
            results[f"{label}, full suite"] = {"exit": code, "summary": summary}
    return results


if __name__ == "__main__":
    results = main()
    (OUT / "result.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    lines = [f"## Probe: {CASE}", ""]
    lines.append((CASE_DIR / "about.txt").read_text(encoding="utf-8").strip())
    for tree, tests in results.items():
        lines.append(f"\n**{tree}**")
        lines += [f"- `{name}`: {state}" for name, state in tests.items()]
    for extra in sorted(OUT.glob("*.txt")):
        lines.append(f"\n`{extra.name}`\n```\n{extra.read_text()[:3000]}\n```")
    text = "\n".join(lines) + "\n"
    with open(os.environ.get("GITHUB_STEP_SUMMARY", OUT / "summary.md"), "a") as fh:
        fh.write(text)
    print(text)
