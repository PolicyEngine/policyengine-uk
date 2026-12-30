from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence


class tax_credits(Variable):
    value_type = float
    entity = BenUnit
    label = "Tax Credits"
    documentation = "Value of the Tax Credits (benefits) for this family"
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2002/2008/regulation/9"

    def formula(benunit, period, parameters):
        if not parameters(period).gov.dwp.tax_credits.active:
            return benunit.empty_array()
        amount = add(
            benunit,
            period,
            ["working_tax_credit_pre_minimum", "child_tax_credit_pre_minimum"],
        )
        min_benefit = parameters(period).gov.dwp.tax_credits.min_benefit
        # Reg 9: no rate under £26.00. The two stored amounts are whole pence,
        # but their sum can fall just short of one.
        pence = whole_pence(amount)
        return where(pence < min_benefit * 100, 0, pence / 100)
