from policyengine_uk.model_api import *


class widowed_parents_allowance_assessed_weekly_additional_pension(Variable):
    value_type = float
    entity = Person
    label = "Weekly additional pension paid with Widowed Parent's Allowance"
    documentation = (
        "The weekly amount paid on top of the basic allowance for the "
        "partner's additional State Pension, after halving it where the "
        "partner died after 5 October 2002. This is a weekly amount at the "
        "year's own rate, so enter it again for each year."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    default_value = 0
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/39C"
