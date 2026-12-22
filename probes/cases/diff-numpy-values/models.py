import numpy


class ProbeVectorField(models.TextField):
    def from_db_value(self, value, expression, connection):
        return numpy.array([float(x) for x in value.split(",")])

    def get_prep_value(self, value):
        return ",".join(str(float(x)) for x in value)


class ProbeVector(models.Model):
    embedding = ProbeVectorField()
    history = HistoricalRecords()
