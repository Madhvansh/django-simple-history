class ProbeReason(models.Model):
    label = models.CharField(max_length=30)


class ProbeOrder(models.Model):
    number = models.IntegerField(default=1)
    history = HistoricalRecords(
        history_change_reason_field=models.ForeignKey(
            ProbeReason, null=True, on_delete=models.SET_NULL, related_name="+"
        )
    )
