from datetime import datetime

from django.core.exceptions import FieldFetchBlocked
from django.db.models import FETCH_PEERS, FETCH_RAISE
from django.test import TestCase

from ..models import TestOrganizationWithHistory as Org


class ProbeTest(TestCase):
    def historic(self):
        Org.objects.create(name="lonely")
        return Org.history.as_of(datetime.now()).get(name="lonely")

    def test_missing_relation_on_historic_instance_is_absent(self):
        self.assertFalse(hasattr(self.historic(), "historic_participant"))

    def test_absence_is_cached_on_historic_instance(self):
        historic = self.historic()
        with self.assertNumQueries(1):
            hasattr(historic, "historic_participant")
            hasattr(historic, "historic_participant")

    def test_fetch_mode_raise_still_blocks_on_live_instance(self):
        Org.objects.create(name="a")
        org = Org.objects.fetch_mode(FETCH_RAISE).get(name="a")
        with self.assertRaises(FieldFetchBlocked):
            hasattr(org, "historic_participant")

    def test_fetch_mode_peers_still_batches_on_live_instances(self):
        for name in ("a", "b", "c"):
            Org.objects.create(name=name)
        orgs = list(Org.objects.fetch_mode(FETCH_PEERS))
        with self.assertNumQueries(1):
            for org in orgs:
                hasattr(org, "historic_participant")
