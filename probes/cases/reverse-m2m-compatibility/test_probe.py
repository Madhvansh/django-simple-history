from django.test import TestCase

from ..models import ProbeArticle, ProbeAscent, ProbeTag


class ProbeTest(TestCase):
    def test_subclass_that_overrides_m2m_changed(self):
        tag = ProbeTag.objects.create(name="a")
        ascent = ProbeAscent.objects.create()
        ascent.tags.add(tag)
        self.assertEqual(ascent.history.first().tags.count(), 1)

    def test_object_hidden_by_default_manager(self):
        tag = ProbeTag.objects.create(name="a")
        draft = ProbeArticle.everything.create()
        tag.probearticle_set.add(draft)
        latest = ProbeArticle.history.filter(id=draft.pk).first()
        self.assertEqual(latest.tags.count(), 1)
