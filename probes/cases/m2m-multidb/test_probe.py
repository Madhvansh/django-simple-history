from datetime import datetime

from django.test import TestCase, override_settings

from ..models import Place, PollWithManyToMany


class WriteToDefault:
    def db_for_write(self, model, **hints):
        return "default"

    def allow_relation(self, obj1, obj2, **hints):
        return True


class ProbeTest(TestCase):
    databases = {"default", "other"}

    def test_no_router_object_lives_in_other(self):
        poll = PollWithManyToMany.objects.using("other").create(
            question="q", pub_date=datetime.now()
        )
        poll.places.add(Place.objects.using("other").create(name="p"))
        record = PollWithManyToMany.history.filter(id=poll.pk).first()
        self.assertEqual(record.places.count(), 1)

    def test_router_writes_to_default_object_loaded_from_other(self):
        now = datetime.now()
        poll = PollWithManyToMany.objects.create(question="q", pub_date=now)
        place = Place.objects.create(name="p")
        PollWithManyToMany.objects.using("other").bulk_create(
            [PollWithManyToMany(pk=poll.pk, question="q", pub_date=now)]
        )
        with override_settings(DATABASE_ROUTERS=[WriteToDefault()]):
            loaded = PollWithManyToMany.objects.using("other").get(pk=poll.pk)
            loaded.places.add(place)
            rows = PollWithManyToMany.places.through.objects.using("default")
            self.assertEqual(rows.count(), 1)
            record = PollWithManyToMany.history.filter(id=poll.pk).first()
            self.assertEqual(record.places.count(), 1)
