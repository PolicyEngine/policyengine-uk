from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pension_credit.savings_credit.savings_credit_income import (
    savings_credit_incomes,
)
from policyengine_uk.utils.dates import MONTHS_FROM_TAX_YEAR_START_TO_MID_YEAR


class is_savings_credit_eligible(Variable):
    label = "Eligible for Savings Credit"
    entity = BenUnit
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/3",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/3ZA",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/7A",
    )

    def formula(benunit, period, parameters):
        member = benunit.members("is_claimant_or_partner", period)
        meets_age = benunit.members("meets_savings_credit_age_requirement", period)
        qualifies = benunit.any(member & meets_age)
        _, income, margin = savings_credit_incomes(benunit, period, parameters)
        sc = parameters(period).gov.dwp.pension_credit.savings_credit
        relation_type = benunit("relation_type", period)
        threshold = 100 * sc.threshold[relation_type] * WEEKS_IN_YEAR
        meets_income_threshold = income > threshold + margin
        eligible = qualifies & meets_income_threshold
        if period.start.year < 2016:
            return eligible

        # Section 3ZA tests pensionable age alone. A partner could have
        # reached it before the cutoff but still be under 65 in 2016-17.
        months_from_cutoff = (
            12 * (period.start.year - sc.cutoff_year)
            + MONTHS_FROM_TAX_YEAR_START_TO_MID_YEAR
        )
        reached_later = (
            benunit.members("months_since_state_pension_age", period)
            <= months_from_cutoff
        )
        has_later_member = benunit.any(member & ~meets_age & reached_later)
        protected = benunit(
            "has_continuous_savings_credit_award_since_before_april_2016", period
        )
        return eligible & (~has_later_member | protected)
