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
