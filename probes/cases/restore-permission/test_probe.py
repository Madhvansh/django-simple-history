from datetime import datetime

from django.contrib import admin
from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.contrib.messages.storage.fallback import FallbackStorage
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, TestCase

from simple_history.admin import HistoricalRevertMixin

from ..models import Poll


class ProbeAdmin(HistoricalRevertMixin, admin.ModelAdmin):
    pass


class ProbeTest(TestCase):
    def test_get_without_permission_does_not_restore(self):
        poll = Poll.objects.create(question="q", pub_date=datetime.now())
        pk = poll.pk
        poll.delete()
        record = Poll.history.get(id=pk, history_type="-")
        user = get_user_model().objects.create_user("nobody", is_staff=True)
        request = RequestFactory().get("/", {"revert_id": record.pk})
        request.user = user
        request.session = {}
        request._messages = FallbackStorage(request)
        try:
            ProbeAdmin(Poll.history.model, AdminSite()).changelist_view(request)
        except PermissionDenied:
            pass
        self.assertFalse(
            Poll.objects.filter(pk=pk).exists(),
            "a GET by a user without permissions restored the object",
        )
