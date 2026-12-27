from policyengine_uk.model_api import *


class firm_special_tax_site_first_year_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm special tax site first-year allowance"
    documentation = (
        "First-year allowance of 100% on new special-rate plant and machinery "
        "for use primarily in a freeport or investment zone tax site (CAA "
        "2001 s.45O). Main-rate plant is left out, as full expensing gives "
        "the same 100% and the super-deduction gave 130%."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/45O",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/52",
    )

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.special_tax_sites.capital_allowances.first_year_allowance_rate
        return rate * firm("firm_special_tax_site_special_rate_expenditure", period)
