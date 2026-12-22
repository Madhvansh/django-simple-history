from django.test import TestCase

from simple_history.utils import update_change_reason

from ..models import ProbeJson


class ProbeTest(TestCase):
    def check(self, value):
        obj = ProbeJson.objects.create(name="a", data=value)
        update_change_reason(obj, "why")
        self.assertEqual(obj.history.first().history_change_reason, "why")

    def test_null(self):
        self.check(None)

    def test_dict(self):
        self.check({"a": 1})

    def test_list(self):
        self.check([1, 2])

    def test_string(self):
        self.check("x")
