"""Second round of probe cases: follow-ups to the first run's findings."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "cases"


def read(case, name):
    path = ROOT / case / name
    return path.read_text(encoding="utf-8") if path.exists() else None


def write(case, about, config, test, models=None):
    directory = ROOT / case
    directory.mkdir(parents=True, exist_ok=True)
    files = {
        "about.txt": about + "\n",
        "case.json": json.dumps(config, indent=1) + "\n",
        "test_probe.py": test,
        "models.py": models,
    }
    for name, text in files.items():
        if text:
            (directory / name).write_text(text, encoding="utf-8", newline="\n")


write(
    "reverse-add-excluded-fields",
    "#1268 and #1408 (no linked PR): reverse .add() when the other side has "
    "excluded_fields. #1654 is run to see whether it fixes them too.",
    {"prs": [1654]},
    '''from datetime import datetime

from django.test import TestCase

from ..models import ProbeAuthor, ProbeBook


class ProbeTest(TestCase):
    def test_reverse_add(self):
        author = ProbeAuthor.objects.create()
        book = ProbeBook.objects.create(reviewed=datetime.now())
        book.authors.add(author)
        self.assertEqual(author.history.first().books.count(), 1)
''',
    '''class ProbeBook(models.Model):
    reviewed = models.DateTimeField(null=True)
    history = HistoricalRecords(excluded_fields=["reviewed"])


class ProbeAuthor(models.Model):
    books = models.ManyToManyField(ProbeBook, related_name="authors")
    history = HistoricalRecords(m2m_fields=[books])
''',
)

write(
    "delete-with-history-router",
    "#980 on main: cascade_delete_history when a router keeps history elsewhere.",
    {"prs": []},
    '''from django.test import TestCase, override_settings

from ..models import ProbeCascade


class HistoryRouter:
    def db_for_read(self, model, **hints):
        if model._meta.object_name == "HistoricalProbeCascade":
            return "other"

    db_for_write = db_for_read


@override_settings(DATABASE_ROUTERS=[HistoryRouter()])
class ProbeTest(TestCase):
    databases = {"default", "other"}

    def test_delete_removes_history_from_the_history_database(self):
        obj = ProbeCascade.objects.create()
        history = ProbeCascade.history.model.objects.using("other")
        self.assertEqual(history.count(), 1)
        obj.delete()
        self.assertEqual(history.count(), 0)
''',
    '''class ProbeCascade(models.Model):
    history = HistoricalRecords(cascade_delete_history=True)
''',
)

for source in ("diff-custom-user-id", "late-field-with-m2m"):
    write(
        f"{source}-1597",
        read(source, "about.txt").strip() + " Same test on #1597.",
        {"prs": [1597], "main": False},
        read(source, "test_probe.py"),
        read(source, "models.py"),
    )

write(
    "m2m-multidb-suggested",
    "#1666 with two changes: pick the database with router.db_for_write(), and "
    "copy foreign key ids instead of related objects.",
    {
        "prs": [1666],
        "main": False,
        "full_suite": True,
        "patches": {
            "1666": [
                {
                    "file": "simple_history/models.py",
                    "replace": [
                        [
                            "through_model.objects.using(instance._state.db)",
                            "through_model.objects.using(\n"
                            "                router.db_for_write("
                            "through_model, instance=instance)\n            )",
                        ],
                        [
                            "[f.name for f in through_model._meta.fields]",
                            "[f.attname for f in through_model._meta.fields]",
                        ],
                        [
                            "from django.db import models\n",
                            "from django.db import models, router\n",
                        ],
                    ],
                }
            ]
        },
    },
    read("m2m-multidb", "test_probe.py"),
)

write(
    "reverse-one-to-one-suggested",
    "#1653 plus one line that caches the miss.",
    {
        "prs": [1653],
        "main": False,
        "patches": {
            "1653": [
                {
                    "file": "simple_history/models.py",
                    "replace": [
                        [
                            "if isinstance(exc, queryset.model.DoesNotExist):\n",
                            "if isinstance(exc, queryset.model.DoesNotExist):\n"
                            "                "
                            "self.related.set_cached_value(instance, None)\n",
                        ]
                    ],
                }
            ]
        },
    },
    read("reverse-one-to-one", "test_probe.py"),
)

write(
    "rebase-1492-by-hand",
    "#1492 with main's tests/models.py plus the PR's one new model.",
    {
        "prs": [1492],
        "main": False,
        "full_suite": True,
        "union": ["simple_history/tests/models.py"],
        "rewrite": {
            "simple_history/tests/models.py": '''

class ModelWithAllNoDBIndex(models.Model):
    name = models.CharField(max_length=15, db_index=True)
    name_no_index = models.CharField(max_length=15)
    fk = models.ForeignKey(
        "Library", on_delete=models.CASCADE, null=True, related_name="+"
    )
    history = HistoricalRecords(no_db_index="__all__")
'''
        },
    },
    read("rebase-1492", "test_probe.py"),
)
