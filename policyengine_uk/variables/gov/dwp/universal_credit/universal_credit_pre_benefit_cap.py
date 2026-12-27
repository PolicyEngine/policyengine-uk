from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_award_periods import split_year


class universal_credit_pre_benefit_cap(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit before benefit cap"
    documentation = (
        "Total entitlement to Universal Credit: the maximum amount less the "
        "income reduction, or nothing for a family that takes Tax-Free "
        "Childcare instead (forgoes_universal_credit_for_tax_free_childcare). "
        "A family that does so for one half of 2021-22 gets the other half's "
        "award (uc_half_year_forgone). In 2021-22 it is the sum of the year's "
        "assessment periods, each in whole pence."
    )
    definition_period = YEAR
    unit = GBP
    category = BENEFIT
    defined_for = "claims_universal_credit"
    current_law_read = True

    def formula(benunit, period, parameters):
        award = benunit("uc_maximum_amount", period) - benunit(
            "uc_income_reduction", period
        )
        forgoes = benunit("forgoes_universal_credit_for_tax_free_childcare", period)
        periods = split_year(benunit, period, parameters)
        if periods is not None:
            # Whole pence in each period, where the maximum amount for the year
            # can have parts of a penny.
            claimed = sum(amount for _, amount in periods) / 100
            by_the_year = benunit("uc_counts_the_whole_year", period)
            award = where(by_the_year, award, claimed)
        return where(forgoes, 0, award)
