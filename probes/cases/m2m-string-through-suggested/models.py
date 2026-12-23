class ProbeThing(models.Model):
    pass


class ProbeTwoStringThrough(models.Model):
    alpha = models.ManyToManyField(
        ProbeThing, through="ProbeFirstThrough", related_name="+"
    )
    beta = models.ManyToManyField(
        ProbeThing, through="ProbeSecondThrough", related_name="+"
    )
    history = HistoricalRecords(m2m_fields=[alpha, beta])


class ProbeFirstThrough(models.Model):
    owner = models.ForeignKey(ProbeTwoStringThrough, on_delete=models.CASCADE)
    thing = models.ForeignKey(ProbeThing, on_delete=models.CASCADE)


class ProbeSecondThrough(models.Model):
    owner = models.ForeignKey(ProbeTwoStringThrough, on_delete=models.CASCADE)
    thing = models.ForeignKey(ProbeThing, on_delete=models.CASCADE)
