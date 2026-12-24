class ProbeDeferManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().defer("body")


class ProbeDeferred(models.Model):
    title = models.CharField(max_length=10)
    body = models.TextField()
    objects = ProbeDeferManager()
    history = HistoricalRecords(excluded_fields=["body"])
