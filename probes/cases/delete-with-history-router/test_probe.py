from django.test import TestCase, override_settings

from ..models import ProbeCascade


class HistoryRouter:
    def db_for_read(self, model, **hints):
        if model._meta.object_name == "HistoricalProbeCascade":
            return "other"

    db_for_write = db_for_read


@override_settings(DATABASE_ROUTERS=[HistoryRouter()])
class ProbeTest(TestCase):
    databases = {"default", "other"}

    def test_delete_removes_history_from_the_history_database(self):
        obj = ProbeCascade.objects.create()
        history = ProbeCascade.history.model.objects.using("other")
        self.assertEqual(history.count(), 1)
        obj.delete()
        self.assertEqual(history.count(), 0)
