from io import StringIO

import numpy
from django.core.management import call_command
from django.test import TestCase

from ..models import ProbeArray


class ProbeTest(TestCase):
    def save_twice(self, first, second):
        obj = ProbeArray.objects.create(values=numpy.array(first, dtype=float))
        obj.values = numpy.array(second, dtype=float)
        obj.save()
        return obj

    def clean(self):
        call_command(
            "clean_duplicate_history", "--auto", stdout=StringIO(), stderr=StringIO()
        )

    def test_cleanup_keeps_empty_to_one(self):
        obj = self.save_twice([], [5])
        self.clean()
        self.assertEqual(obj.history.count(), 2)

    def test_cleanup_keeps_one_to_three(self):
        obj = self.save_twice([5], [5, 5, 5])
        self.clean()
        self.assertEqual(obj.history.count(), 2)

    def test_cleanup_removes_real_duplicate(self):
        obj = self.save_twice([1, 2], [1, 2])
        self.clean()
        self.assertEqual(obj.history.count(), 1)
