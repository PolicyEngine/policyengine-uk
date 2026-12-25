from policyengine_uk.model_api import *


class sda_maternity_allowance_weeks(Variable):
    value_type = float
    entity = Person
    label = "Weeks of Maternity Allowance overlapping Severe Disablement Allowance"
    documentation = (
        "Weeks of Maternity Allowance during the SDA award, including "
        "fractions of a week. Zero means unknown. Enter the combined duration "
        "in sda_overlapping_benefit_weeks if benefits coincide."
    )
    definition_period = YEAR
    unit = "week"
    reference = "https://www.legislation.gov.uk/uksi/1979/597/regulation/4"
