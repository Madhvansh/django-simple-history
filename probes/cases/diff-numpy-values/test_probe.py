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
