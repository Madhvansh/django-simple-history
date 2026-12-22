class ProbeJson(models.Model):
    name = models.CharField(max_length=10)
    data = models.JSONField(null=True, blank=True)
    history = HistoricalRecords()
