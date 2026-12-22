from datetime import datetime

from django.test import TestCase

from ..models import ProbeAuthor, ProbeBook


class ProbeTest(TestCase):
    def test_reverse_add(self):
        author = ProbeAuthor.objects.create()
        book = ProbeBook.objects.create(reviewed=datetime.now())
        book.authors.add(author)
        self.assertEqual(author.history.first().books.count(), 1)
