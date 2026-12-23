from datetime import datetime

from django.test import TestCase

from ..models import (
    Place,
    PollWithManyToMany,
    ProbeChildA,
    ProbeChildB,
    ProbeProxy,
    ProbeThing,
)


class ProbeTest(TestCase):
    def test_m2m_add_through_a_proxy_model(self):
        poll = PollWithManyToMany.objects.create(
            question="q", pub_date=datetime.now()
        )
        place = Place.objects.create(name="p")
        ProbeProxy.objects.get(pk=poll.pk).places.add(place)
        self.assertEqual(poll.history.first().places.count(), 1)

    def test_issue_1435_two_children_of_one_parent(self):
        thing = ProbeThing.objects.create()
        for model in (ProbeChildA, ProbeChildB):
            child = model.objects.create()
            child.things.add(thing)
            self.assertEqual(child.history.first().things.count(), 1)
