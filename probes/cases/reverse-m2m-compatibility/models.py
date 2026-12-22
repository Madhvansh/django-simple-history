class ProbeRecords(HistoricalRecords):
    def m2m_changed(
        self, instance, action, attr, pk_set, reverse, model=None, **kwargs
    ):
        return super().m2m_changed(instance, action, attr, pk_set, reverse, **kwargs)


class ProbeTag(models.Model):
    name = models.CharField(max_length=30)


class ProbeAscent(models.Model):
    tags = models.ManyToManyField(ProbeTag)
    history = ProbeRecords(m2m_fields=[tags])


class ProbePublished(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(published=True)


class ProbeArticle(models.Model):
    published = models.BooleanField(default=False)
    tags = models.ManyToManyField(ProbeTag)
    objects = ProbePublished()
    everything = models.Manager()
    history = HistoricalRecords(m2m_fields=[tags])
