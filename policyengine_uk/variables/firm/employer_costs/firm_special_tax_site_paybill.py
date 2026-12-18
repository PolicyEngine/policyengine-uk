from policyengine_uk.model_api import *


class firm_special_tax_site_paybill(Variable):
    value_type = float
    entity = Firm
    label = (
        "Earnings of employees eligible for special tax site National Insurance relief"
    )
    documentation = (
        "Class 1 earnings in the year of the employees counted in "
        "firm_special_tax_site_employees, for the part of the year in which "
        "their earnings can be relieved. Part of firm_paybill."
    )
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.average_earnings"
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = "https://www.legislation.gov.uk/ukpga/2022/9/section/1"
