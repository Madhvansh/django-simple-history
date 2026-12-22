"""Write the probe cases to probes/cases. Run once, locally, before committing."""

import json
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "cases"


def case(name, about, prs, test, models=None, **config):
    directory = ROOT / name
    directory.mkdir(parents=True, exist_ok=True)

    def write(filename, text):
        (directory / filename).write_text(text, encoding="utf-8", newline="\n")

    write("about.txt", about + "\n")
    write("case.json", json.dumps({"prs": prs, **config}, indent=1) + "\n")
    write("test_probe.py", textwrap.dedent(test).lstrip())
    if models:
        write("models.py", textwrap.dedent(models).lstrip())


THING = """
class ProbeThing(models.Model):
    pass
"""

# 1. String `through` models: the deferred callback reads the loop variable late.
case(
    "m2m-string-through",
    "Two m2m_fields whose `through` models are strings defined after the model.",
    [1359, 1390],
    models=THING
    + """

class ProbeTwoStringThrough(models.Model):
    alpha = models.ManyToManyField(
        ProbeThing, through="ProbeFirstThrough", related_name="+"
    )
    beta = models.ManyToManyField(
        ProbeThing, through="ProbeSecondThrough", related_name="+"
    )
    history = HistoricalRecords(m2m_fields=[alpha, beta])


class ProbeFirstThrough(models.Model):
    owner = models.ForeignKey(ProbeTwoStringThrough, on_delete=models.CASCADE)
    thing = models.ForeignKey(ProbeThing, on_delete=models.CASCADE)


class ProbeSecondThrough(models.Model):
    owner = models.ForeignKey(ProbeTwoStringThrough, on_delete=models.CASCADE)
    thing = models.ForeignKey(ProbeThing, on_delete=models.CASCADE)
""",
    test="""
    from django.test import TestCase

    from ..models import ProbeThing, ProbeTwoStringThrough


    class ProbeTest(TestCase):
        def test_each_history_relation_uses_its_own_through_model(self):
            history = ProbeTwoStringThrough.history.model
            self.assertEqual(
                [history.alpha.model.__name__, history.beta.model.__name__],
                ["HistoricalProbeFirstThrough", "HistoricalProbeSecondThrough"],
            )

        def test_adding_to_alpha_is_recorded_under_alpha(self):
            owner = ProbeTwoStringThrough.objects.create()
            owner.alpha.add(ProbeThing.objects.create())
            record = owner.history.first()
            self.assertEqual([record.alpha.count(), record.beta.count()], [1, 0])
    """,
)

# 2. m2m_models keyed by (class name, field).
case(
    "m2m-proxy-and-mti",
    "m2m change through a proxy of a tracked model, and the reproducer of #1435.",
    [1438],
    models=THING
    + """

class ProbeProxy(PollWithManyToMany):
    class Meta:
        proxy = True


class ProbeBase(models.Model):
    things = models.ManyToManyField(ProbeThing, blank=True, related_name="+")


class ProbeChildA(ProbeBase):
    pass


class ProbeChildB(ProbeBase):
    pass


register(ProbeBase)
register(ProbeChildA, m2m_fields=["things"])
register(ProbeChildB, m2m_fields=["things"])
""",
    test="""
    from datetime import datetime

    from django.test import TestCase

    from ..models import (
        Place,
        PollWithManyToMany,
        ProbeChildA,
        ProbeChildB,
        ProbeProxy,
        ProbeThing,
    )


    class ProbeTest(TestCase):
        def test_m2m_add_through_a_proxy_model(self):
            poll = PollWithManyToMany.objects.create(
                question="q", pub_date=datetime.now()
            )
            place = Place.objects.create(name="p")
            ProbeProxy.objects.get(pk=poll.pk).places.add(place)
            self.assertEqual(poll.history.first().places.count(), 1)

        def test_issue_1435_two_children_of_one_parent(self):
            thing = ProbeThing.objects.create()
            for model in (ProbeChildA, ProbeChildB):
                child = model.objects.create()
                child.things.add(thing)
                self.assertEqual(child.history.first().things.count(), 1)
    """,
)

# 3. Where should the through rows be read from?
case(
    "m2m-multidb",
    "m2m history with two databases: without a router, and with a router that "
    "writes to the primary while the object was loaded from another alias.",
    [1666],
    test="""
    from datetime import datetime

    from django.test import TestCase, override_settings

    from ..models import Place, PollWithManyToMany


    class WriteToDefault:
        def db_for_write(self, model, **hints):
            return "default"

        def allow_relation(self, obj1, obj2, **hints):
            return True


    class ProbeTest(TestCase):
        databases = {"default", "other"}

        def test_no_router_object_lives_in_other(self):
            poll = PollWithManyToMany.objects.using("other").create(
                question="q", pub_date=datetime.now()
            )
            poll.places.add(Place.objects.using("other").create(name="p"))
            record = PollWithManyToMany.history.filter(id=poll.pk).first()
            self.assertEqual(record.places.count(), 1)

        def test_router_writes_to_default_object_loaded_from_other(self):
            now = datetime.now()
            poll = PollWithManyToMany.objects.create(question="q", pub_date=now)
            place = Place.objects.create(name="p")
            PollWithManyToMany.objects.using("other").bulk_create(
                [PollWithManyToMany(pk=poll.pk, question="q", pub_date=now)]
            )
            with override_settings(DATABASE_ROUTERS=[WriteToDefault()]):
                loaded = PollWithManyToMany.objects.using("other").get(pk=poll.pk)
                loaded.places.add(place)
                rows = PollWithManyToMany.places.through.objects.using("default")
                self.assertEqual(rows.count(), 1)
                record = PollWithManyToMany.history.filter(id=poll.pk).first()
                self.assertEqual(record.places.count(), 1)
    """,
    patches={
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
                        "from django.db import models\n",
                        "from django.db import models, router\n",
                    ],
                ],
            }
        ]
    },
)

# 4. .only() next to a default manager that uses select_related().
case(
    "excluded-fields-select-related",
    "excluded_fields on a model whose default manager uses select_related().",
    [1672],
    models=THING
    + """

class ProbeOwnerManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().select_related("owner")


class ProbeSelected(models.Model):
    owner = models.ForeignKey(ProbeThing, null=True, on_delete=models.CASCADE)
    note = models.CharField(max_length=10)
    objects = ProbeOwnerManager()
    history = HistoricalRecords(excluded_fields=["note"])
""",
    test="""
    from datetime import datetime

    from django.test import TestCase

    from ..models import ProbeSelected, ProbeThing


    class ProbeTest(TestCase):
        def setUp(self):
            self.obj = ProbeSelected.objects.create(
                owner=ProbeThing.objects.create(), note="n"
            )

        def test_record_instance(self):
            self.assertEqual(self.obj.history.first().instance.note, "n")

        def test_as_of(self):
            [found] = ProbeSelected.history.as_of(datetime.now())
            self.assertEqual(found.note, "n")
    """,
    patches={
        "1672": [
            {
                "file": "simple_history/utils.py",
                "replace": [
                    [
                        "model.objects.only(*attnames)",
                        "model.objects.select_related(None).only(*attnames)",
                    ]
                ],
            }
        ]
    },
)

# 5. Default diff fields must not include the library's own user-id column.
case(
    "diff-custom-user-id",
    "A model with history_user_id_field: who saved is not a change to the object.",
    [1593, 1596],
    models="""
class ProbeUserId(models.Model):
    name = models.CharField(max_length=10)
    history = HistoricalRecords(
        history_user_id_field=models.IntegerField(null=True)
    )
""",
    test="""
    from io import StringIO

    from django.core.management import call_command
    from django.test import TestCase

    from ..models import ProbeUserId


    class ProbeTest(TestCase):
        def setUp(self):
            self.obj = ProbeUserId.objects.create(name="a")
            self.obj.save()
            new, old = self.obj.history.all()
            new.history_user_id, old.history_user_id = 2, 1
            new.save()
            old.save()

        def test_diff_has_no_changes(self):
            new, old = self.obj.history.all()
            self.assertEqual(new.diff_against(old).changed_fields, [])

        def test_duplicate_is_still_cleaned(self):
            call_command(
                "clean_duplicate_history", "tests.probeuserid", stdout=StringIO()
            )
            self.assertEqual(self.obj.history.count(), 1)
    """,
)

# 6. Re-creating history models in ready().
case(
    "late-field-with-m2m",
    "A field added after class_prepared on a model that also tracks m2m_fields.",
    [1596],
    models=THING
    + """

class ProbeLate(models.Model):
    things = models.ManyToManyField(ProbeThing, related_name="+")
    history = HistoricalRecords(m2m_fields=[things])


ProbeLate.add_to_class("extra", models.CharField(max_length=5, default=""))
""",
    test="""
    from django.test import TestCase

    from ..models import ProbeLate, ProbeThing


    class ProbeTest(TestCase):
        def test_one_record_per_change(self):
            obj = ProbeLate.objects.create()
            obj.things.add(ProbeThing.objects.create())
            self.assertEqual(obj.history.count(), 2)

        def test_late_field_is_tracked(self):
            names = [f.name for f in ProbeLate.history.model._meta.fields]
            self.assertIn("extra", names)
    """,
)

# 7. Restoring through a GET parameter.
case(
    "restore-permission",
    "HistoricalRevertMixin: a staff user with no permissions sends a plain GET.",
    [1554],
    main=False,
    test="""
    from datetime import datetime

    from django.contrib import admin
    from django.contrib.admin.sites import AdminSite
    from django.contrib.auth import get_user_model
    from django.contrib.messages.storage.fallback import FallbackStorage
    from django.core.exceptions import PermissionDenied
    from django.test import RequestFactory, TestCase

    from simple_history.admin import HistoricalRevertMixin

    from ..models import Poll


    class ProbeAdmin(HistoricalRevertMixin, admin.ModelAdmin):
        pass


    class ProbeTest(TestCase):
        def test_get_without_permission_does_not_restore(self):
            poll = Poll.objects.create(question="q", pub_date=datetime.now())
            pk = poll.pk
            poll.delete()
            record = Poll.history.get(id=pk, history_type="-")
            user = get_user_model().objects.create_user("nobody", is_staff=True)
            request = RequestFactory().get("/", {"revert_id": record.pk})
            request.user = user
            request.session = {}
            request._messages = FallbackStorage(request)
            try:
                ProbeAdmin(Poll.history.model, AdminSite()).changelist_view(request)
            except PermissionDenied:
                pass
            self.assertFalse(
                Poll.objects.filter(pk=pk).exists(),
                "a GET by a user without permissions restored the object",
            )
    """,
)

# 8. The two reverse one-to-one fixes side by side.
case(
    "reverse-one-to-one",
    "#1653 against #1590: the bug, caching, and Django 6.1 fetch modes.",
    [1653, 1590],
    test="""
    from datetime import datetime

    from django.core.exceptions import FieldFetchBlocked
    from django.db.models import FETCH_PEERS, FETCH_RAISE
    from django.test import TestCase

    from ..models import TestOrganizationWithHistory as Org


    class ProbeTest(TestCase):
        def historic(self):
            Org.objects.create(name="lonely")
            return Org.history.as_of(datetime.now()).get(name="lonely")

        def test_missing_relation_on_historic_instance_is_absent(self):
            self.assertFalse(hasattr(self.historic(), "historic_participant"))

        def test_absence_is_cached_on_historic_instance(self):
            historic = self.historic()
            with self.assertNumQueries(1):
                hasattr(historic, "historic_participant")
                hasattr(historic, "historic_participant")

        def test_fetch_mode_raise_still_blocks_on_live_instance(self):
            Org.objects.create(name="a")
            org = Org.objects.fetch_mode(FETCH_RAISE).get(name="a")
            with self.assertRaises(FieldFetchBlocked):
                hasattr(org, "historic_participant")

        def test_fetch_mode_peers_still_batches_on_live_instances(self):
            for name in ("a", "b", "c"):
                Org.objects.create(name=name)
            orgs = list(Org.objects.fetch_mode(FETCH_PEERS))
            with self.assertNumQueries(1):
                for org in orgs:
                    hasattr(org, "historic_participant")
    """,
)

# 9. Cleaning the history of deleted objects.
case(
    "clean-duplicates-deleted",
    "#1645: a pk that was deleted, re-created and deleted again; and a table "
    "with more live rows than SQLite allows query parameters.",
    [1645],
    test="""
    from datetime import datetime
    from io import StringIO
    from unittest.mock import patch

    from django.core.management import call_command
    from django.test import TestCase

    from simple_history.management.commands.clean_duplicate_history import Command

    from ..models import Poll


    def clean():
        call_command("clean_duplicate_history", "tests.poll", stdout=StringIO())


    class ProbeTest(TestCase):
        def test_both_creations_of_a_reused_pk_are_kept(self):
            for _ in range(2):
                poll = Poll.objects.create(
                    pk=7, question="q", pub_date=datetime(2020, 1, 1)
                )
                poll.delete()
            clean()
            self.assertEqual(Poll.history.filter(id=7, history_type="+").count(), 2)

        def test_300000_live_rows(self):
            date = datetime(2020, 1, 1)
            Poll.objects.bulk_create(
                [Poll(question="q", pub_date=date) for _ in range(300_000)]
            )
            Poll.objects.create(question="gone", pub_date=date).delete()
            with patch.object(Command, "_process_instance", lambda *a, **k: None):
                clean()
    """,
    patches={
        "1645": [
            {
                "file": "simple_history/management/commands/"
                "clean_duplicate_history.py",
                "replace": [
                    [
                        '.exclude(**{f"{pk_name}__in": all_pks})',
                        '.exclude(**{f"{pk_name}__in": '
                        "model._base_manager.values(pk_name)})",
                    ]
                ],
            }
        ]
    },
)

# 10. A test for #1601, which has none.
case(
    "clean-duplicates-prefetch",
    "A test for #1480 (#1601 adds none): default manager with prefetch_related().",
    [1601],
    models=THING
    + """

class ProbePrefetchManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().prefetch_related("things")


class ProbePrefetch(models.Model):
    things = models.ManyToManyField(ProbeThing, related_name="+")
    objects = ProbePrefetchManager()
    history = HistoricalRecords()
""",
    test="""
    from io import StringIO

    from django.core.management import call_command
    from django.test import TestCase

    from ..models import ProbePrefetch


    class ProbeTest(TestCase):
        def test_clean_duplicates_with_prefetching_manager(self):
            obj = ProbePrefetch.objects.create()
            obj.save()
            call_command(
                "clean_duplicate_history", "tests.probeprefetch", stdout=StringIO()
            )
            self.assertEqual(obj.history.count(), 1)
    """,
)

# 11. update_change_reason with a nullable JSONField.
case(
    "change-reason-null-json",
    "#1181 on SQLite: update_change_reason() on a model with a JSONField.",
    [1282],
    models="""
class ProbeJson(models.Model):
    name = models.CharField(max_length=10)
    data = models.JSONField(null=True, blank=True)
    history = HistoricalRecords()
""",
    test="""
    from django.test import TestCase

    from simple_history.utils import update_change_reason

    from ..models import ProbeJson


    class ProbeTest(TestCase):
        def check(self, value):
            obj = ProbeJson.objects.create(name="a", data=value)
            update_change_reason(obj, "why")
            self.assertEqual(obj.history.first().history_change_reason, "why")

        def test_null(self):
            self.check(None)

        def test_dict(self):
            self.check({"a": 1})

        def test_list(self):
            self.check([1, 2])

        def test_string(self):
            self.check("x")
    """,
)

# 12. Input handling of --default-date.
case(
    "populate-default-date",
    "#1494 with a value that is not a date.",
    [1494],
    main=False,
    test="""
    from datetime import datetime
    from io import StringIO

    from django.core.management import CommandError, call_command
    from django.test import TestCase

    from ..models import Poll


    class ProbeTest(TestCase):
        def test_bad_date_is_reported_as_a_command_error(self):
            Poll.objects.create(question="q", pub_date=datetime.now())
            Poll.history.all().delete()
            with self.assertRaises(CommandError):
                call_command(
                    "populate_history",
                    "tests.poll",
                    "--default-date=yesterday",
                    stdout=StringIO(),
                    stderr=StringIO(),
                )
    """,
)

# 13. #1646 with real numpy instead of a stand-in.
case(
    "diff-numpy-values",
    "#1585 with a real numpy-backed field.",
    [1646],
    pip=["numpy"],
    models="""
import numpy


class ProbeVectorField(models.TextField):
    def from_db_value(self, value, expression, connection):
        return numpy.array([float(x) for x in value.split(",")])

    def get_prep_value(self, value):
        return ",".join(str(float(x)) for x in value)


class ProbeVector(models.Model):
    embedding = ProbeVectorField()
    history = HistoricalRecords()
""",
    test="""
    import numpy
    from django.test import TestCase

    from ..models import ProbeVector


    class ProbeTest(TestCase):
        def diff(self, first, second):
            obj = ProbeVector.objects.create(embedding=numpy.array(first))
            obj.embedding = numpy.array(second)
            obj.save()
            new, old = ProbeVector.history.filter(id=obj.pk)
            return new.diff_against(old).changed_fields

        def test_changed_vector(self):
            self.assertEqual(self.diff([1, 2], [1, 3]), ["embedding"])

        def test_same_vector(self):
            self.assertEqual(self.diff([1, 2], [1, 2]), [])
    """,
)

# 14. Behaviour #1558 changes while optimising.
case(
    "bulk-history-explicit-none",
    "bulk_history_create() when an object says _history_user = None on purpose.",
    [1558],
    test="""
    from datetime import datetime

    from django.contrib.auth import get_user_model
    from django.test import TestCase

    from ..models import Poll


    class ProbeTest(TestCase):
        def test_explicit_none_beats_default_user(self):
            user = get_user_model().objects.create_user("u")
            poll = Poll(id=1, question="q", pub_date=datetime.now())
            poll._history_user = None
            Poll.history.bulk_history_create([poll], default_user=user)
            self.assertIsNone(Poll.history.get().history_user)
    """,
)

# 15. The three latest_of_each() fixes, same scenarios, and their SQL.
for number in (1635, 1657, 1660):
    case(
        f"latest-of-each-{number}",
        f"#{number}: identical history_date, several objects, a deletion, as_of().",
        [number],
        test="""
        import os
        from datetime import datetime

        from django.test import TestCase

        from ..models import RankedDocument


        class ProbeTest(TestCase):
            def setUp(self):
                self.kept = RankedDocument.objects.create(rank=1)
                self.kept.rank = 2
                self.kept.save()
                self.gone = RankedDocument.objects.create(rank=3)
                self.gone_pk = self.gone.pk
                self.gone.delete()
                RankedDocument.history.update(history_date=datetime(2020, 1, 1))

            def test_one_latest_record_per_object(self):
                latest = RankedDocument.history.latest_of_each()
                self.assertEqual(
                    sorted((r.id, r.history_type) for r in latest),
                    sorted([(self.kept.pk, "~"), (self.gone_pk, "-")]),
                )

            def test_as_of_leaves_out_the_deleted_object(self):
                found = RankedDocument.history.as_of(datetime.now())
                self.assertEqual([(d.pk, d.rank) for d in found], [(self.kept.pk, 2)])

            def test_save_sql(self):
                sql = str(RankedDocument.history.all().latest_of_each().query)
                with open(os.path.join(os.environ["PROBE_OUT"], "sql.txt"), "w") as f:
                    f.write(sql)
        """,
    )

# 16. Would #1492 pass after a rebase that keeps both sides?
case(
    "rebase-1492",
    "#1492 merged keeping both sides of the CHANGES.rst and test-model conflicts.",
    [1492],
    main=False,
    union=["simple_history/tests/models.py"],
    full_suite=True,
    test="""
    from django.test import TestCase


    class ProbeTest(TestCase):
        def test_loads(self):
            pass
    """,
)

print(sorted(p.name for p in ROOT.iterdir()))
