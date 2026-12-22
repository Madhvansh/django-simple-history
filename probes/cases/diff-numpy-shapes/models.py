import json  # noqa: E402

import numpy  # noqa: E402


class ProbeArrayField(models.TextField):
    def from_db_value(self, value, expression, connection):
        return numpy.array(json.loads(value), dtype=float)

    def get_prep_value(self, value):
        return json.dumps(numpy.asarray(value).tolist())


class ProbeArray(models.Model):
    values = ProbeArrayField()
    history = HistoricalRecords()
