class ProbeThing(models.Model):
    pass


class ProbeLate(models.Model):
    things = models.ManyToManyField(ProbeThing, related_name="+")
    history = HistoricalRecords(m2m_fields=[things])


ProbeLate.add_to_class("extra", models.CharField(max_length=5, default=""))
