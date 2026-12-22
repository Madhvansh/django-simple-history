class ProbeThing(models.Model):
    pass


class ProbePrefetchManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().prefetch_related("things")


class ProbePrefetch(models.Model):
    things = models.ManyToManyField(ProbeThing, related_name="+")
    objects = ProbePrefetchManager()
    history = HistoricalRecords()
