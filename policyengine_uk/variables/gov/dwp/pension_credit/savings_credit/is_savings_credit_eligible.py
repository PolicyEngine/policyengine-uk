from policyengine_uk.model_api import *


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
        person = benunit.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        meets_age = benunit.any(
            claimant_or_partner & person("meets_savings_credit_age_requirement", period)
        )
        reached_before_cutoff = person(
            "reached_state_pension_age_before_savings_credit_cutoff", period
        )
        spans_cutoff = benunit.any(
            claimant_or_partner & reached_before_cutoff
        ) & benunit.any(claimant_or_partner & ~reached_before_cutoff)
        continuity_required = (period.start.year >= 2016) & spans_cutoff
        meets_continuity = ~continuity_required | benunit(
            "has_continuous_pre_2016_savings_credit", period
        )
        income = benunit("savings_credit_income", period)
        sc = parameters(period).gov.dwp.pension_credit.savings_credit
        relation_type = benunit("relation_type", period)
        threshold = sc.threshold[relation_type] * WEEKS_IN_YEAR
        meets_income_threshold = income > threshold
        return meets_age & meets_continuity & meets_income_threshold
