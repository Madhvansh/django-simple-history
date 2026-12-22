class ProbeCascade(models.Model):
    history = HistoricalRecords(cascade_delete_history=True)
