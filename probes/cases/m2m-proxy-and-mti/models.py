class ProbeThing(models.Model):
    pass


class ProbeProxy(PollWithManyToMany):
    class Meta:
        proxy = True


class ProbeBase(models.Model):
    things = models.ManyToManyField(ProbeThing, blank=True, related_name="+")


class ProbeChildA(ProbeBase):
    pass


class ProbeChildB(ProbeBase):
    pass


register(ProbeBase)
register(ProbeChildA, m2m_fields=["things"])
register(ProbeChildB, m2m_fields=["things"])
