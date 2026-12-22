"""Run one probe test module in the current directory's tree; write JSON results."""

import json
import os
import sys
import unittest

sys.path.insert(0, os.getcwd())

import django  # noqa: E402
from django.conf import settings  # noqa: E402
from django.test.runner import DiscoverRunner  # noqa: E402

import runtests  # noqa: E402

out = sys.argv[1]
settings.configure(**runtests.get_default_settings(database_name="sqlite3"))
django.setup()


class Runner(DiscoverRunner):
    def run_suite(self, suite, **kwargs):
        def walk(node):
            for test in node:
                if isinstance(test, unittest.TestSuite):
                    yield from walk(test)
                else:
                    yield test

        names = {t.id(): "ok" for t in walk(suite)}
        result = super().run_suite(suite, **kwargs)
        for kind, items in (("FAIL", result.failures), ("ERROR", result.errors)):
            for test, trace in items:
                last = trace.strip().splitlines()[-1]
                names[test.id()] = f"{kind}: {last[:300]}"
        with open(out, "w", encoding="utf-8") as fh:
            json.dump({k.rsplit(".", 1)[-1]: v for k, v in names.items()}, fh)
        return result


Runner(verbosity=2).run_tests(["simple_history.tests.tests.test_zz_probe"])
