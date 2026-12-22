import os
from datetime import datetime

from django.test import TestCase

from ..models import RankedDocument


class ProbeTest(TestCase):
    def setUp(self):
        self.kept = RankedDocument.objects.create(rank=1)
        self.kept.rank = 2
        self.kept.save()
        self.gone = RankedDocument.objects.create(rank=3)
        self.gone_pk = self.gone.pk
        self.gone.delete()
        RankedDocument.history.update(history_date=datetime(2020, 1, 1))

    def test_one_latest_record_per_object(self):
        latest = RankedDocument.history.latest_of_each()
        self.assertEqual(
            sorted((r.id, r.history_type) for r in latest),
            sorted([(self.kept.pk, "~"), (self.gone_pk, "-")]),
        )

    def test_as_of_leaves_out_the_deleted_object(self):
        found = RankedDocument.history.as_of(datetime.now())
        self.assertEqual([(d.pk, d.rank) for d in found], [(self.kept.pk, 2)])

    def test_save_sql(self):
        sql = str(RankedDocument.history.all().latest_of_each().query)
        with open(os.path.join(os.environ["PROBE_OUT"], "sql.txt"), "w") as f:
            f.write(sql)
