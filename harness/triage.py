"""Triage one upstream pull request. PR=0 means unmodified main (the baseline)."""
# 23 Dec: repeated for three pull requests after their authors pushed new commits.

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

UPSTREAM = "https://github.com/django-commons/django-simple-history.git"
PR = int(os.environ["PR"])
BASE = os.environ["BASE_SHA"]
DJANGO = "Django>=6.1,<6.2"
PYTHONS = ["3.13", "3.15"]

ROOT = Path.cwd()
HARNESS = Path(__file__).resolve().parent
REPO = ROOT / "repo"
OUT = ROOT / "out"
OUT.mkdir(exist_ok=True)

result = {"pr": PR, "base": BASE}


def sh(args, cwd=REPO, log=None, timeout=600, env=None):
    """Run a command, return (exit code, combined output)."""
    if env is None:
        # Code from pull requests does not get the runner's workflow variables.
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("GITHUB_", "ACTIONS_", "RUNNER_", "INPUT_"))
        }
    try:
        proc = subprocess.run(
            args,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            env=env,
        )
        code, text = proc.returncode, proc.stdout.decode(errors="replace")
    except subprocess.TimeoutExpired as exc:
        code = 124
        text = (exc.stdout or b"").decode(errors="replace") + "\nTIMEOUT"
    if log:
        with open(OUT / log, "a", encoding="utf-8") as fh:
            fh.write(f"$ {' '.join(map(str, args))}\n{text}\n[exit {code}]\n")
    return code, text


def git(*args, cwd=REPO):
    code, text = sh(["git", *args], cwd=cwd)
    if code:
        raise RuntimeError(f"git {' '.join(args)} failed: {text}")
    return text.strip()


def is_test_path(path):
    return path.startswith(
        ("simple_history/tests/", "simple_history/registry_tests/", "requirements/")
    ) or path in ("runtests.py", "tox.ini")


def save():
    (OUT / "result.json").write_text(json.dumps(result, indent=1), encoding="utf-8")


def suite(python, cwd, name, list_only=False):
    out = OUT / f"{name}.json"
    args = [python, str(HARNESS / "run_suite.py"), str(out)]
    if list_only:
        args.append("--list")
    code, text = sh(args, cwd=cwd, log=f"{name}.log", timeout=600)
    data = json.loads(out.read_text()) if out.exists() else {}
    data["exit"] = code
    if not data.get("finished"):
        data["tail"] = text[-3000:]
    return data


def brief(data):
    return {
        "exit": data["exit"],
        "finished": data.get("finished", False),
        "ran": data.get("ran", 0),
        "skipped": data.get("skipped", 0),
        "failures": data.get("failures", []),
        "errors": data.get("errors", []),
        "tail": data.get("tail", ""),
    }


def make_venv(version):
    path = ROOT / f"venv{version}"
    code, text = sh([f"python{version}", "-m", "venv", str(path)], cwd=ROOT)
    python = str(path / "bin" / "python")
    code, text = sh(
        [
            python,
            "-m",
            "pip",
            "install",
            "-q",
            "-r",
            "requirements/test.txt",
            DJANGO,
            "-e",
            ".",
        ],
        log=f"install{version}.log",
    )
    if code:
        raise RuntimeError(f"install failed on {version}: {text[-2000:]}")
    _, django = sh([python, "-c", "import django;print(django.__version__)"])
    result.setdefault("django", {})[version] = django.strip()
    return python


def main():
    sh(["git", "clone", "-q", UPSTREAM, str(REPO)], cwd=ROOT)
    git("config", "user.name", "triage")
    git("config", "user.email", "triage@example.invalid")
    git("checkout", "-q", "--detach", BASE)

    if PR:
        git("fetch", "-q", "origin", f"refs/pull/{PR}/head:pr")
        result["head"] = git("rev-parse", "pr")
        merge_base = git("merge-base", BASE, "pr")
        result["behind"] = int(git("rev-list", "--count", f"{merge_base}..{BASE}"))
        changed = git("diff", "--name-only", "--no-renames", f"{BASE}...pr").split("\n")
        changed = [c for c in changed if c]
        result["changed"] = changed
        code, text = sh(["git", "merge", "--no-ff", "--no-edit", "pr"], log="merge.log")
        if code == 0:
            result["merge"] = "clean"
        else:
            conflicts = git("diff", "--name-only", "--diff-filter=U").split("\n")
            result["conflicts"] = conflicts
            trivial = all(
                c in ("CHANGES.rst", "AUTHORS.rst", "README.rst")
                or c.startswith("docs/")
                for c in conflicts
                if c
            )
            if trivial and any(conflicts):
                for path in conflicts:
                    code, _ = sh(["git", "checkout", "--ours", "--", path])
                    if code:
                        sh(["git", "rm", "-q", "--", path])
                    else:
                        git("add", "--", path)
                git("commit", "-q", "--no-edit")
                result["merge"] = "conflicts-docs-only"
            else:
                sh(["git", "merge", "--abort"])
                result["merge"] = "conflicts"
                return
    else:
        changed = []
        result["merge"] = "baseline"

    merged = git("rev-parse", "HEAD")
    pythons = {version: make_venv(version) for version in PYTHONS}

    result["suite"] = {}
    for version, python in pythons.items():
        data = suite(python, REPO, f"suite{version}")
        result["suite"][version] = brief(data)
        if version == "3.13":
            result["ids"] = data.get("ids", [])
        save()

    py = pythons["3.13"]

    # Do the pull request's tests fail against main's source code?
    test_files = [c for c in changed if is_test_path(c)]
    source_files = [
        c for c in changed if c.startswith("simple_history/") and not is_test_path(c)
    ]
    result["test_files"] = test_files
    result["source_files"] = source_files
    if PR:
        prove = ROOT / "prove"
        git("worktree", "add", "-q", "--detach", str(prove), BASE)
        base_ids = suite(py, prove, "baselist", list_only=True).get("ids", [])
        result["new_ids"] = sorted(set(result.get("ids", [])) - set(base_ids))
        result["removed_ids"] = sorted(set(base_ids) - set(result.get("ids", [])))
        if test_files and source_files:
            for path in test_files:
                if (REPO / path).exists():
                    git("checkout", "-q", merged, "--", path, cwd=prove)
                else:
                    (prove / path).unlink(missing_ok=True)
            result["prove"] = brief(suite(py, prove, "prove"))
        save()

    # Translation files, only when the package itself changed.
    if not PR or source_files:
        if not shutil.which("msgfmt"):
            sh(["sudo", "apt-get", "update", "-qq"], cwd=ROOT)
            sh(["sudo", "apt-get", "install", "-y", "-qq", "gettext"], cwd=ROOT)
        git("status", "--porcelain")
        code, text = sh(
            [py, "-m", "simple_history.tests.generated_file_checks.check_translations"],
            log="translations.log",
        )
        result["translations"] = {"exit": code, "tail": "" if not code else text[-1500:]}
        sh(["git", "checkout", "-q", "--", "simple_history/locale"])

    # Docs build with warnings as errors.
    docs_touched = any(
        c.startswith("docs/") or c in ("README.rst", "CHANGES.rst") for c in changed
    )
    if not PR or docs_touched:
        code, text = sh(
            [py, "-m", "pip", "install", "-q", "-r", "requirements/docs.txt"],
            log="docs.log",
        )
        code, text = sh(
            [
                str(Path(py).parent / "sphinx-build"),
                "-W",
                "--keep-going",
                "-b",
                "html",
                "docs",
                str(ROOT / "html"),
            ],
            log="docs.log",
        )
        result["docs"] = {"exit": code, "tail": "" if not code else text[-1500:]}

    # Lint with main's pre-commit configuration.
    config = ROOT / "pre-commit.yaml"
    config.write_text(git("show", f"{BASE}:.pre-commit-config.yaml") + "\n")
    files = [c for c in changed if (REPO / c).is_file()]
    if not PR or files:
        sh([py, "-m", "pip", "install", "-q", "pre-commit"], log="lint.log")
        shutil.copy(config, REPO / ".triage-pre-commit.yaml")
        args = [py, "-m", "pre_commit", "run", "-c", ".triage-pre-commit.yaml"]
        args += ["--files", *files] if PR else ["--all-files"]
        code, text = sh(args, log="lint.log", timeout=900)
        result["lint"] = {"exit": code, "tail": "" if not code else text[-2500:]}


def summary():
    lines = [f"## PR {PR}" if PR else "## Baseline: main"]
    lines.append(f"- base `{BASE[:9]}`, head `{result.get('head', '-')[:9]}`")
    merge = result.get("merge", "?")
    if result.get("conflicts"):
        merge += f" ({', '.join(result['conflicts'])})"
    lines.append(f"- merge: **{merge}**, {result.get('behind', 0)} commits behind")
    for version, data in result.get("suite", {}).items():
        bad = data["failures"] + data["errors"]
        state = "pass" if data["exit"] == 0 else "FAIL"
        lines.append(
            f"- Python {version}, Django {result['django'][version]}, sqlite: "
            f"**{state}**, {data['ran']} tests, {len(bad)} failing"
        )
        lines += [f"  - `{t}`" for t in bad[:15]]
    if PR and result.get("merge") != "conflicts":
        lines.append(f"- new test ids: {len(result.get('new_ids', []))}")
        prove = result.get("prove")
        if prove:
            bad = prove["failures"] + prove["errors"]
            lines.append(
                f"- PR tests on main source: {len(bad)} failing of {prove['ran']}"
                + ("" if prove["finished"] else " (suite did not start)")
            )
            lines += [f"  - `{t}`" for t in bad[:25]]
        else:
            lines.append("- PR tests on main source: not applicable")
    for key in ("translations", "docs", "lint"):
        if key in result:
            state = "pass" if result[key]["exit"] == 0 else "FAIL"
            lines.append(f"- {key}: {state}")
    if result.get("crash"):
        lines.append(f"- **harness error**: `{result['crash'][:500]}`")
    text = "\n".join(lines) + "\n"
    with open(os.environ.get("GITHUB_STEP_SUMMARY", OUT / "summary.md"), "a") as fh:
        fh.write(text)
    print(text)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # report, do not lose the partial result
        result["crash"] = repr(exc)
    save()
    summary()
    sys.exit(1 if result.get("crash") else 0)
