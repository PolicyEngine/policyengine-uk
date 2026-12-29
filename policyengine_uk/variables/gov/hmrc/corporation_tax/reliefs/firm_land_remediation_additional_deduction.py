from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_loss_sources import (
    property_land_remediation_deduction,
)


class firm_land_remediation_additional_deduction(Variable):
    value_type = float
    entity = Firm
    label = "Firm land remediation additional deduction"
    documentation = (
        "Additional deduction for qualifying land remediation expenditure "
        "(CTA 2009 s.1149): 50% of the spend, taken off the profits of "
        "the trade or UK property business on top of the spend itself, so "
        "relief is 150% in all. It is the sum for the trade "
        "(firm_land_remediation_expenditure) and the UK property business "
        "(firm_land_remediation_expenditure_property_business). Companies only."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = "https://www.legislation.gov.uk/ukpga/2009/4/section/1149"

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.reliefs.land_remediation.additional_deduction_rate
        spend = max_(firm("firm_land_remediation_expenditure", period), 0)
        return rate * spend + property_land_remediation_deduction(
            firm, period, parameters
        )
