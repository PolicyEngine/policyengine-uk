from policyengine_uk.model_api import *


class best_start_foods_estimated_delivery_date(Variable):
    label = "Best Start Foods estimated delivery date for the child"
    documentation = (
        "Estimated delivery date as a YYYYMMDD integer. For a child born "
        "before this date, Best Start Foods can use its first anniversary "
        "to determine how long the higher rate applies. A value of zero "
        "uses the date of birth."
    )
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "date"
    reference = "https://www.legislation.gov.uk/ssi/2019/193/regulation/13"
