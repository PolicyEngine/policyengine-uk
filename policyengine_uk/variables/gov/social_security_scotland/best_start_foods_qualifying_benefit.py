from policyengine_uk.model_api import *


class best_start_foods_qualifying_benefit(Variable):
    label = "Receives a qualifying benefit for Best Start Foods"
    documentation = (
        "Until 26 February 2024 Universal Credit, Housing Benefit and tax "
        "credits qualified only up to an income limit. The model spreads "
        "annual income evenly over assessment periods and weeks. For tax "
        "credits it reads the claimants' relevant income "
        "(tax_credits_relevant_income), which is the current year's unless "
        "the previous year's is entered. A family with both tax credits takes "
        "the lower limit set for that case. The four-week Working Tax Credit "
        "run-on is not modelled."
    )
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2019/193/regulation/10/2023-04-15",
        "https://www.legislation.gov.uk/ssi/2023/371/regulation/2/made",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.social_security_scotland.best_start_foods
        limit = p.income_limit

        def income_within(variable, annual_limit):
            # Without a limit the income is not needed.
            if np.isinf(annual_limit):
                return True
            return benunit(variable, period) <= annual_limit

        universal_credit = (benunit("universal_credit", period) > 0) & income_within(
            "uc_earned_income_before_work_allowance",
            limit.universal_credit * MONTHS_IN_YEAR,
        )
        housing_benefit = (benunit("housing_benefit", period) > 0) & income_within(
            "housing_benefit_applicable_income",
            limit.housing_benefit * WEEKS_IN_YEAR,
        )
        child_tax_credit = benunit("child_tax_credit", period) > 0
        working_tax_credit = benunit("working_tax_credit", period) > 0
        tax_credits = where(
            child_tax_credit,
            where(
                working_tax_credit,
                income_within(
                    "tax_credits_relevant_income",
                    limit.child_and_working_tax_credit,
                ),
                income_within("tax_credits_relevant_income", limit.child_tax_credit),
            ),
            working_tax_credit & p.working_tax_credit_alone_qualifies,
        )
        return (
            universal_credit
            | housing_benefit
            | tax_credits
            | (benunit("pension_credit", period) > 0)
            | (benunit("income_support", period) > 0)
            | (benunit("claimant_or_partner_jsa_income", period) > 0)
            | (benunit("claimant_or_partner_esa_income", period) > 0)
        )
