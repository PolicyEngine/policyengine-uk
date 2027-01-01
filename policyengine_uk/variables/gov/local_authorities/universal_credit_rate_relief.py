from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.share_of_domestic_rates import (
    default_rates_share,
)
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.local_authorities.housing_benefit_rate_rebate import (
    reported_rate_rebate,
)


class universal_credit_rate_relief(Variable):
    value_type = float
    entity = BenUnit
    label = "Rate Relief with Universal Credit"
    documentation = (
        "Rate Relief on the domestic rates of a Northern Ireland family on "
        "Universal Credit (SR 2017/184 regulation 10): its rates, less 15% of "
        "any income above its Universal Credit maximum amount. Income is net "
        "earnings as Universal Credit counts them, less half the work "
        "allowance, plus unearned income, plus the Universal Credit award "
        "after the benefit cap and before deductions. The rates are the "
        "family's share of the bill, by the people liable for the home, after "
        "Disabled Person's Allowance (Rates (Northern Ireland) Order 1977 "
        "article 31A(14)). A family on Housing Benefit can't get it. The model "
        "leaves out the exception for a family in specified or temporary "
        "accommodation that has another home (regulation 10(2)). The regulations fix the "
        "income figures at the date of the claim and once a year after that; "
        "enter rate_relief_assessed_excess if pay varies."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "would_claim_universal_credit_rate_relief"
    reference = (
        "https://www.legislation.gov.uk/nisr/2017/184/regulation/10",
        "https://www.legislation.gov.uk/nisr/2017/184/regulation/11",
    )

    def formula_2017_01_01(benunit, period, parameters):
        p = parameters(
            period
        ).gov.local_authorities.domestic_rates.universal_credit_rate_relief
        if not p.in_effect:
            return benunit.empty_array()
        country = benunit.household("country", period)
        award = benunit("universal_credit", period)
        if is_supplied_input(benunit, "universal_credit", period, award):
            # Regulation 10(1)(d): the supplied award establishes entitlement.
            entitled = award > 0
        else:
            # Regulation 2 includes calculated awards capped or deducted to nil.
            entitled = benunit("is_uc_entitled", period)
            award = benunit("universal_credit_pre_benefit_cap", period) - benunit(
                "uc_benefit_cap_reduction_after_floor", period
            )
        on_housing_benefit = (benunit("housing_benefit", period) > 0) | (
            reported_rate_rebate(benunit, period) > 0
        )
        eligible = (
            (country == country.possible_values.NORTHERN_IRELAND)
            & entitled
            & ~on_housing_benefit
        )
        bill = max_(benunit.household("domestic_rates", period), 0)
        share = benunit("share_of_domestic_rates", period)
        share = where(share == -1, default_rates_share(benunit, period), share)
        rates = (
            bill
            - benunit.household("domestic_rates_disabled_persons_allowance", period)
        ) * min_(1, max_(0, share))
        earnings = max_(
            benunit("uc_earned_income_before_work_allowance", period)
            - benunit("uc_work_allowance", period) * p.work_allowance_share,
            0,
        )
        income = earnings + benunit("uc_unearned_income", period) + award
        excess = max_(income - benunit("uc_maximum_amount", period), 0)
        assessed = benunit("rate_relief_assessed_excess", period)
        excess = where(assessed >= 0, 12 * assessed, excess)
        return where(eligible, max_(rates - excess * p.withdrawal_rate, 0), 0)
