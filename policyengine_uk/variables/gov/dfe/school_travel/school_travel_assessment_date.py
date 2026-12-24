from datetime import date
import numpy as np
from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import SchoolTravelDate


class school_travel_assessment_date(SchoolTravelDate):
    value_type = date
    entity = Person
    label = "School travel assessment date"
    definition_period = YEAR
    quantity_type = STOCK
    default_value = date(1, 1, 1)
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = "Explicit calendar assessment date; ISO YYYY-MM-DD in 2026. 0001-01-01, null or omission means missing. A date without a full year, month and day is an error."

    def formula(person, period, parameters):
        return np.full(
            person.count, np.datetime64("0001-01-01", "D"), dtype="datetime64[D]"
        )
