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
