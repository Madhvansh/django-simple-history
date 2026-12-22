class ProbeThing(models.Model):
    pass


class ProbeOwnerManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().select_related("owner")


class ProbeSelected(models.Model):
    owner = models.ForeignKey(ProbeThing, null=True, on_delete=models.CASCADE)
    note = models.CharField(max_length=10)
    objects = ProbeOwnerManager()
    history = HistoricalRecords(excluded_fields=["note"])
