from django.test import TestCase

from ..models import ProbeThing, ProbeTwoStringThrough


class ProbeTest(TestCase):
    def test_each_history_relation_uses_its_own_through_model(self):
        history = ProbeTwoStringThrough.history.model
        self.assertEqual(
            [history.alpha.model.__name__, history.beta.model.__name__],
            ["HistoricalProbeFirstThrough", "HistoricalProbeSecondThrough"],
        )

    def test_adding_to_alpha_is_recorded_under_alpha(self):
        owner = ProbeTwoStringThrough.objects.create()
        owner.alpha.add(ProbeThing.objects.create())
        record = owner.history.first()
        self.assertEqual([record.alpha.count(), record.beta.count()], [1, 0])
