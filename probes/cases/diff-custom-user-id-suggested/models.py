class ProbeUserId(models.Model):
    name = models.CharField(max_length=10)
    history = HistoricalRecords(
        history_user_id_field=models.IntegerField(null=True)
    )
