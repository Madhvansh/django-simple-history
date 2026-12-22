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
