from policyengine_uk.model_api import *


class universal_credit_rate_relief_above_report(Variable):
    value_type = float
    entity = BenUnit
    label = "Rate Relief with Universal Credit above the family's report"
    documentation = (
        "The part of a family's Rate Relief (universal_credit_rate_relief) "
        "above the Council Tax Reduction it reports. A Northern Ireland "
        "report may be this same relief (policyengine-uk#2681), and "
        "household_benefits already counts it."
    )
    definition_period = YEAR
    unit = GBP

    def formula(benunit, period, parameters):
        return max_(
            benunit("universal_credit_rate_relief", period)
            - benunit("council_tax_benefit", period)
            - benunit("domestic_rates_support_removed", period),
            0,
        )
