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
