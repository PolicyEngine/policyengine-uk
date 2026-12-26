from policyengine_uk.model_api import *


class meets_wtc_schedule_1(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Working Tax Credit disability disadvantage test"
    documentation = (
        "Whether a disability puts this worker at a disadvantage in getting "
        "a job under Schedule 1. Assumed true when testing a qualifying "
        "case. Set false if the worker does not meet Schedule 1."
    )
    definition_period = YEAR
    default_value = True
    reference = "https://www.legislation.gov.uk/uksi/2002/2005/schedule/1"
