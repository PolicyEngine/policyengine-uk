from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.support_for_mortgage_interest._qualifying_benefit import (
    gets_legacy_benefit,
    gets_universal_credit,
    income_above_guarantee,
    on_pension_credit_route,
)


class support_for_mortgage_interest_loan(Variable):
    value_type = float
    entity = BenUnit
    label = "Support for Mortgage Interest loan"
    documentation = (
        "The loan that the Department for Work and Pensions (in Northern "
        "Ireland, the Department for Communities) offers towards mortgage "
        "interest in the year, if the family takes it up. It is normally paid "
        "to the lender, and the family repays it with interest when the home is "
        "sold or changes hands. It is a debt, so it is not income: no measure "
        "of household income, benefits or government spending counts it. "
        "The loan is the amount owed, up to £200,000 or £100,000, times the "
        "standard interest rate, less income above the Pension Credit minimum "
        "guarantee, deductions for non-dependants (not on Universal Credit) and "
        "mortgage insurance payments (not on Pension Credit), for the part of "
        "the year after the waiting period. Nil before 6 April 2018, when help "
        "with mortgage interest was part of the benefits instead: the model "
        "does not include that. "
        "Not modelled: loans for adaptations for a disabled person, which the "
        "limit leaves out; a family with too much income for one of the older "
        "benefits by less than the loan; and the four weeks of payments after a "
        "return to work."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/2",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/3",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/8",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/10",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/11",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/13",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/14",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/14A",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/11",
        "https://www.legislation.gov.uk/ukpga/2016/7/section/18",
    )

    def formula(benunit, period, parameters):
        capital = max_(0, benunit("support_for_mortgage_interest_loan_capital", period))
        if not capital.any():
            return benunit.empty_array()
        p = parameters(period).gov.dwp.support_for_mortgage_interest
        rate = p.standard_interest_rate
        # Loans began on 6 April 2018, and the other parameters start then.
        if rate == 0:
            return benunit.empty_array()

        universal_credit = gets_universal_credit(benunit, period)
        legacy = gets_legacy_benefit(benunit, period)
        pension_credit = on_pension_credit_route(benunit, period)
        # Until 2 April 2023 reg. 3(4) refused the offer to a Universal Credit
        # claimant with any earned income, or whose partner had some.
        if not p.universal_credit_allows_earned_income:
            universal_credit = universal_credit & (
                benunit("uc_earned_income_before_work_allowance", period) == 0
            )

        # Reg. 11(1), steps 3 and 4.
        limit = where(
            benunit("support_for_mortgage_interest_higher_limit_applies", period),
            p.capital_limit.higher,
            p.capital_limit.lower,
        )
        interest = min_(capital, limit) * rate
        # An entitled Universal Credit claimant has no unearned income above
        # their maximum amount, nor a claimant of an older benefit any income
        # above their applicable amount.
        excess_income = where(
            pension_credit, income_above_guarantee(benunit, period), 0
        )
        # Reg. 14 uses the qualifying benefit's own deductions. Those for
        # Pension Credit and ESA have the same weekly amounts as Housing
        # Benefit's, so the model reads Housing Benefit's for all. It has no
        # other housing costs to share them with.
        non_dependants = where(
            legacy | pension_credit,
            benunit("housing_benefit_non_dep_deductions", period),
            0,
        )
        full_year = max_(0, interest - excess_income - non_dependants)

        # Reg. 8(1): the loan starts after the qualifying period.
        served = max_(
            0, benunit("support_for_mortgage_interest_months_on_benefit", period)
        )
        qualifying_period = select(
            [universal_credit, legacy],
            [
                p.qualifying_period.universal_credit,
                p.qualifying_period.legacy_benefits * MONTHS_IN_YEAR / WEEKS_IN_YEAR,
            ],
            default=0,
        )
        wait = max_(0, qualifying_period - served) / MONTHS_IN_YEAR
        # Income-related ESA ends part-way through 2026-27 for most claimants,
        # and the loan ends with it unless Universal Credit follows.
        person = benunit.members
        on_esa_alone = (
            legacy
            & (benunit("income_support", period) == 0)
            & (benunit("claimant_or_partner_jsa_income", period) == 0)
        )
        payable_until = where(
            on_esa_alone,
            benunit.max(
                person("esa_income_payable_share", period)
                * person("is_claimant_or_partner", period)
            ),
            1,
        )
        share_of_year = max_(0, payable_until - wait)

        # Reg. 14A.
        insurance = where(
            pension_credit,
            0,
            max_(
                0, benunit("support_for_mortgage_interest_insurance_payments", period)
            ),
        )
        entitled = universal_credit | legacy | pension_credit
        return entitled * max_(0, full_year * share_of_year - insurance)
