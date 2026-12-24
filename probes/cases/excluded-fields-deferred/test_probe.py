from datetime import datetime

from django.test import TestCase

from ..models import ProbeDeferred


class ProbeTest(TestCase):
    def setUp(self):
        for i in range(3):
            ProbeDeferred.objects.create(title=str(i), body=f"text {i}")

    def test_values(self):
        found = ProbeDeferred.history.as_instances()
        self.assertEqual(sorted(x.body for x in found), ["text 0", "text 1", "text 2"])

    def test_as_instances_takes_two_queries(self):
        with self.assertNumQueries(2):
            list(ProbeDeferred.history.as_instances())

    def test_as_of_takes_two_queries(self):
        with self.assertNumQueries(2):
            list(ProbeDeferred.history.as_of(datetime.now()))
