from policyengine_uk.model_api import *


class widowed_parents_allowance_assessed_partner_death_date(Variable):
    value_type = date
    entity = Person
    label = "Date the partner died, for Widowed Parent's Allowance"
    documentation = (
        "The allowance covers deaths before 6 April 2017. Without a date the "
        "calculated award is zero."
    )
    definition_period = YEAR
    unit = "date"
    default_value = date(9999, 1, 1)
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/39A"
