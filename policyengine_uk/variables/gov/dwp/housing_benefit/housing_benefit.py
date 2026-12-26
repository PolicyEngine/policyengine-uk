from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_award_periods import averaged_over_the_year


class housing_benefit(Variable):
    label = "Housing Benefit"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    defined_for = "would_claim_housing_benefit"

    def formula(benunit, period, parameters):
        housing_benefit_entitlement = benunit("housing_benefit_pre_benefit_cap", period)
        benefit_cap_reduction = benunit("housing_benefit_benefit_cap_reduction", period)
        award = max_(0, housing_benefit_entitlement - benefit_cap_reduction)
        # Universal Credit for some months of 2021-22 passports the family, or
        # exempts a non-dependant, in those months only (SI 2006/213 reg 2(3B)).
        return averaged_over_the_year(
            benunit,
            period,
            parameters,
            "housing_benefit",
            award,
            concerns=lambda: benunit("housing_benefit_eligible", period),
        )
