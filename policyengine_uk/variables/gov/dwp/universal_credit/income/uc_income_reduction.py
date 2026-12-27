from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_award_periods import award_in_each_period


class uc_income_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "reduction from income for Universal Credit"
    documentation = (
        "The taper on earned income above the work allowance, plus all "
        "unearned income, up to the maximum amount (regulation 22). In "
        "2021-22 each of the twelve assessment periods is tested on its own, "
        "in whole pence, with the year's income spread evenly. The taper is "
        "63% for seven of them and 55%, with higher work allowances, for the "
        "five that end on or after 24 November 2021. The first six have the "
        "£20 uplift. The first has the rates of 2020-21, and what its maximum "
        "amount is lower for that counts here too (2.54 pounds for a couple). "
        "In other years the whole year's income is tested against the whole "
        "year's maximum amount. So it is in 2021-22 where the award or a step "
        "on the way to it is an input, and for the homes of "
        "uc_counts_the_whole_year."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "is_uc_eligible"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/22",
        "https://www.legislation.gov.uk/uksi/2021/162/article/33/made",
        "https://www.legislation.gov.uk/uksi/2021/1283/made",
        "https://www.legislation.gov.uk/nisr/2021/302/made",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.means_test
        earned_income = benunit("uc_earned_income", period)
        earned_income_reduction = p.reduction_rate * earned_income
        unearned_income_reduction = benunit("uc_unearned_income", period)
        maximum_credit = benunit("uc_maximum_amount", period)
        total_reduction = earned_income_reduction + unearned_income_reduction
        reduction = min_(
            maximum_credit,
            total_reduction,
        )
        periods = award_in_each_period(benunit, period, parameters)
        if periods is None:
            return reduction
        # A maximum amount with parts of a penny a month can come below its
        # twelve rounded amounts. That isn't a negative reduction.
        award = sum(award for _, award in periods) / 100
        return where(
            benunit("uc_counts_the_whole_year", period),
            reduction,
            max_(maximum_credit - award, 0),
        )
