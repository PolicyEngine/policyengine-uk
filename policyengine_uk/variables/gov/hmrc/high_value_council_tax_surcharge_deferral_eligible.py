from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import (
    exact_amount,
    round_to_penny,
    valued_household_sources,
)
from policyengine_uk.utils.exact_amounts import ExactAmounts, is_abolished
from policyengine_uk.utils.single_precision import whole_pence

SURCHARGE = "high_value_council_tax_surcharge"


def surcharge_abolished(household, period, parameters):
    """Whether a reform takes the whole surcharge out of the tax totals.

    Abolishing council tax does, although the surcharge and the liability
    still report the charge before abolition. So does neutralising or
    abolishing the surcharge variable itself. Removing only council_tax does
    not: the surcharge is then still charged.
    """
    gov = parameters(period).gov
    if gov.contrib.abolish_council_tax:
        return True
    system = household.simulation.tax_benefit_system
    if system.get_variable(SURCHARGE).is_neutralized:
        return True
    return is_abolished(household.simulation, SURCHARGE, period)


def main_home_liability(household, period):
    """The surcharge owed on the main home, the only part that can be deferred.

    The consultation limits deferral to an owner's primary residence and rules
    it out for second homes, and the government's response keeps its criteria.
    """
    return max_(
        household("high_value_council_tax_surcharge_liability", period)
        - household("high_value_council_tax_surcharge_additional_home", period),
        0,
    )


class high_value_council_tax_surcharge_deferral_eligible(Variable):
    value_type = bool
    entity = Household
    label = "Eligible to defer the High Value Council Tax Surcharge"
    documentation = (
        "Whether a household that owes the surcharge on its main home can "
        "defer it: its income is at or below the income limit, or its capital "
        "is at or below the capital limit, or a member meets the disability "
        "criteria. The 19 May 2026 consultation limits deferral to the "
        "owner's main home, so the surcharge on an additional home cannot be "
        "deferred. The 28 October 2026 response confirms the three "
        "routes. Pending regulations, the model uses the consultation's "
        "proposed Council Tax tests: certified severe mental impairment "
        "with a qualifying benefit, or a home with a room or space a disabled "
        "resident needs. council_tax_liability_disregard_category and "
        "has_council_tax_disabled_band_reduction give them where entered. The "
        "model uses is_severely_disabled_for_benefits as a proxy only when "
        "the member's category is unknown. A negative band decision does "
        "not rule out this separate route. The check that the home has "
        "enough equity to secure the debt is not modelled. The "
        "formula makes nobody eligible where a reform abolishes the "
        "surcharge. Set this variable directly where the household's "
        "eligibility is known. An entered value stands even where a reform "
        "abolishes the surcharge, but nothing is deferred then."
    )
    definition_period = YEAR
    reference = [
        "https://www.gov.uk/government/consultations/high-value-council-tax-surcharge/outcome/high-value-council-tax-surcharge-summary-of-responses-and-government-response",
        "https://www.gov.uk/government/consultations/high-value-council-tax-surcharge/high-value-council-tax-surcharge",
        "https://www.legislation.gov.uk/ukpga/1992/14/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/uksi/1992/548/article/3",
        "https://www.legislation.gov.uk/uksi/1992/554/regulation/3",
    ]

    def formula(household, period, parameters):
        if period.start.year < 2028:
            return False
        if surcharge_abolished(household, period, parameters):
            return False
        gov = parameters(period).gov
        p = gov.hmrc.council_tax.high_value_surcharge.deferral

        people = household.members
        entities = {
            source: household.simulation.tax_benefit_system.get_variable(source).entity
            for source in [*p.income.sources, *p.capital.sources]
        }

        # Both tests compare whole pence. Amounts are stored in 32 bits, so
        # pennies that add up to a limit can come out just above it. So the
        # amounts each person's total is made of are added again in 64 bits.
        incomes = ExactAmounts(people, period, parameters)
        income = household.empty_array()
        for source in p.income.sources:
            if entities[source].is_person:
                income = income + household.sum(incomes(source, period))
            else:
                income = income + add(household, period, [source])
        meets_income_test = whole_pence(income) <= whole_pence(p.income.limit)

        # Pension-age Housing Benefit and Council Tax Support value capital in
        # the same words: less 10% where a sale would have expenses, then less
        # any debt secured on it (SI 2006/214 reg. 45; SI 2012/2885 Sch. 1
        # para. 32). So this uses Housing Benefit's valuation, with each
        # Lifetime ISA's surrender value rounded to the penny.
        rules = gov.dwp.housing_benefit.means_test.capital
        holdings = ExactAmounts(household, period, parameters, exact_amount)
        amounts = {}
        for source in p.capital.sources:
            if entities[source].is_person:
                held = round_to_penny(holdings.people(source, period), rules.round_down)
                amount = household.sum(held)
            elif entities[source].key == household.entity.key:
                amount = holdings(source, period)
            else:
                amount = exact_amount(add(household, period, [source]))
            amounts[source] = max_(0, amount)
        capital = valued_household_sources(household, period, rules, amounts)
        meets_capital_test = whole_pence(capital) <= whole_pence(p.capital.limit)

        if p.require_both_tests:
            meets_means_test = meets_income_test & meets_capital_test
        else:
            meets_means_test = meets_income_test | meets_capital_test

        category = people("council_tax_liability_disregard_category", period)
        impaired = category == category.possible_values.SEVERELY_MENTALLY_IMPAIRED
        band = "has_council_tax_disabled_band_reduction"
        unknown = category == category.possible_values.UNKNOWN
        impaired = impaired | (
            unknown & people("is_severely_disabled_for_benefits", period)
        )
        meets_disability_criteria = p.disability_route & (
            household(band, period) | household.any(impaired)
        )

        owes_surcharge = main_home_liability(household, period) > 0
        return owes_surcharge & (meets_means_test | meets_disability_criteria)
