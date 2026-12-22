class ProbeBook(models.Model):
    reviewed = models.DateTimeField(null=True)
    history = HistoricalRecords(excluded_fields=["reviewed"])


class ProbeAuthor(models.Model):
    books = models.ManyToManyField(ProbeBook, related_name="authors")
    history = HistoricalRecords(m2m_fields=[books])
