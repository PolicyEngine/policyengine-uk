from policyengine_uk.model_api import *


class healthy_start_eligible_for_children(Variable):
    label = "Receives a qualifying benefit for Healthy Start for children"
    documentation = (
        "Whether the family's benefits qualify its children under four for "
        "Healthy Start: Universal Credit with earned income within the "
        "monthly limit, Pension Credit with the amount for a child, Income "
        "Support, income-based Jobseeker's Allowance, or Child Tax Credit "
        "within the income limit. The last three need no Working Tax Credit "
        "award, apart from its four-week run-on. Income-related Employment "
        "and Support Allowance qualifies a pregnancy but not a child. The "
        "Universal Credit test looks at the latest two assessment periods; "
        "the model takes the year's average month."
    )
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/478/regulation/4",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dhsc.healthy_start
        if p.basic_rate == 0:
            return benunit.filled_array(False)
        # Paragraphs (8) and (11): earned income as Chapter 2 of Part 6 of the
        # Universal Credit Regulations 2013 calculates it, joint claimants
        # combined. The work allowance belongs to the award, not to Chapter 2.
        universal_credit = (benunit("universal_credit", period) > 0) & (
            benunit("uc_earned_income_before_work_allowance", period)
            <= p.income_limit.universal_credit * MONTHS_IN_YEAR
        )
        pension_credit = (benunit("pension_credit", period) > 0) & (
            benunit("child_minimum_guarantee_addition", period) > 0
        )
        child_tax_credit = (benunit("child_tax_credit", period) > 0) & (
            benunit("tax_credits_current_year_income", period)
            <= p.income_limit.child_tax_credit
        )
        no_working_tax_credit = (benunit("working_tax_credit", period) <= 0) | benunit(
            "working_tax_credit_run_on", period
        )
        legacy_benefits = (
            (benunit("income_support", period) > 0)
            | (benunit("claimant_or_partner_jsa_income", period) > 0)
            | child_tax_credit
        ) & no_working_tax_credit
        return universal_credit | pension_credit | legacy_benefits
