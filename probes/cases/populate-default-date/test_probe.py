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
