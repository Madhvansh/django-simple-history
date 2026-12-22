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
