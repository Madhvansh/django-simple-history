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
