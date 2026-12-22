"""Run the project's own runtests.py from the current directory and record results.

Usage: python run_suite.py OUT.json [--list]
--list only collects test ids, without running them.
"""

import json
import os
import sys
import unittest

from django.test.runner import DiscoverRunner

OUT = sys.argv[1]
LIST_ONLY = "--list" in sys.argv
data = {
    "ids": [],
    "failures": [],
    "errors": [],
    "unexpected": [],
    "ran": 0,
    "skipped": 0,
    "finished": False,
}


def save():
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(data, fh)


def walk(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from walk(test)
        else:
            yield test


original_init = DiscoverRunner.__init__
original_build = DiscoverRunner.build_suite
original_run = DiscoverRunner.run_suite


def init(self, *args, **kwargs):
    kwargs.setdefault("verbosity", 2)
    original_init(self, *args, **kwargs)


def build_suite(self, *args, **kwargs):
    suite = original_build(self, *args, **kwargs)
    data["ids"] += [test.id() for test in walk(suite)]
    save()
    return suite


def run_suite(self, suite, **kwargs):
    result = original_run(self, suite, **kwargs)
    data["ran"] += result.testsRun
    data["skipped"] += len(result.skipped)
    data["failures"] += [test.id() for test, _ in result.failures]
    data["errors"] += [test.id() for test, _ in result.errors]
    data["unexpected"] += [t.id() for t in getattr(result, "unexpectedSuccesses", [])]
    save()
    return result


DiscoverRunner.__init__ = init
DiscoverRunner.build_suite = build_suite
if LIST_ONLY:

    def run_tests(self, test_labels, **kwargs):
        self.build_suite(test_labels)
        return 0

    DiscoverRunner.run_tests = run_tests
else:
    DiscoverRunner.run_suite = run_suite

sys.path.insert(0, os.getcwd())
sys.argv = ["runtests.py"]
import runtests  # noqa: E402

try:
    runtests.main()
except SystemExit as exc:
    data["finished"] = True
    data["exit"] = exc.code
    save()
    raise
