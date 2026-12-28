from policyengine_uk.model_api import *


class universal_credit_pre_benefit_cap(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit before benefit cap"
    documentation = (
        "Total entitlement to Universal Credit: the maximum amount less the "
        "income reduction, or nothing for a family that takes Tax-Free "
        "Childcare instead (forgoes_universal_credit_for_tax_free_childcare)."
    )
    definition_period = YEAR
    unit = GBP
    category = BENEFIT
    defined_for = "claims_universal_credit"
    current_law_read = True

    def formula(benunit, period, parameters):
        # The tax on trade deep inside the income reduction reads this, and
        # under a reform it can measure how gains respond. Working it out here
        # first keeps that measurement from nesting inside the means tests.
        benunit.members("gift_aid_charge", period)
        award = benunit("uc_maximum_amount", period) - benunit(
            "uc_income_reduction", period
        )
        forgoes = benunit("forgoes_universal_credit_for_tax_free_childcare", period)
        return where(forgoes, 0, award)
