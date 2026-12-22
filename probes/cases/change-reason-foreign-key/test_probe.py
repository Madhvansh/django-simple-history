from django.test import TestCase

from ..models import ProbeOrder, ProbeReason


class ProbeTest(TestCase):
    def test_reason_is_saved(self):
        reason = ProbeReason.objects.create(label="returned")
        order = ProbeOrder(number=1)
        order._change_reason = reason
        order.save()
        self.assertEqual(order.history.get().history_change_reason, reason)
