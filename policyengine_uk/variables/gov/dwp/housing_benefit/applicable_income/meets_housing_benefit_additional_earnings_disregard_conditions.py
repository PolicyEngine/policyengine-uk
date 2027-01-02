from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.num_disabled_claimants_or_partners_for_legacy_benefits import (
    has_award_for_legacy_disability_premium,
    meets_legacy_disability_premium_condition,
)
from policyengine_uk.variables.gov.dwp.housing_benefit._esa_components import (
    earnings_component_weeks,
    has_disability_premium,
    hb_claimant_limited_capability,
)


def meets_additional_earnings_disregard_conditions(
    benunit, period, parameters, family_with_child, disabled
):
    """Whether the claimant or partner meets a work condition.

    The pension-age Council Tax Reduction schemes share these conditions but
    have their own definitions of family and lone parent, so the caller says
    whether the benefit unit is a couple with a child or young person, or a
    lone parent (family_with_child), and which people count as disabled.
    """
    p = parameters(period).gov.dwp.housing_benefit.means_test.income_disregard
    person = benunit.members
    claimant_or_partner = person("is_claimant_or_partner", period)
    hours = person("weekly_hours", period)
    works_hours = claimant_or_partner & (hours >= p.worker_hours)
    works_lower_hours = claimant_or_partner & (hours >= p.worker_hours_lower)
    # Para 17(2)(b)(i) and 9(2)(b)(i): one person meets both tests.
    aged_worker = benunit.any(works_hours & (person("age", period) >= p.worker_age))
    # Para 17(2)(b)(ii)-(iii) and 9(2)(b)(ii)-(iii).
    family_worker = family_with_child & benunit.any(works_lower_hours)
    # Para 17(2)(b)(iv)-(v) and 9(2)(b)(iv): the disabled person works.
    disabled_worker = benunit.any(works_lower_hours & disabled)
    return aged_worker | family_worker | disabled_worker


def disabled_for_work_condition(benunit, period, parameters):
    """Who meets paragraph 17(2)(b)(iv) or (v), or 9(2)(b)(iv) and 5(1)."""
    person = benunit.members
    if period.start.year < 2015:
        # The model has no rates of the disability awards before 2015, and no
        # pension-age rules.
        return person("is_disabled_for_benefits", period)
    pension_age = benunit.project(
        benunit("housing_benefit_pension_age_regulations_apply", period)
    )
    barred = benunit.project(hb_claimant_limited_capability(benunit, period))
    # Sch 4 para 17(2)(b)(v) tests a couple's worker personally.
    # Only a single claimant's premium route depends on para 13(9).
    couple = benunit.project(benunit("is_couple", period))
    award = has_award_for_legacy_disability_premium(person, period, parameters)
    under_age = ~person("has_attained_state_pension_credit_qualifying_age", period)
    disabled = meets_legacy_disability_premium_condition(person, period, parameters)
    return (disabled & (pension_age | couple | ~barred)) | (
        award & (pension_age | (couple & under_age))
    )


def additional_disregard_weeks(benunit, period, parameters):
    """All year for a qualifying worker, otherwise qualifying ESA weeks."""
    person = benunit.members
    has_child = benunit.any(
        person("is_child_or_young_person_for_housing_benefit", period)
    )
    family = (benunit("is_couple", period) & has_child) | benunit(
        "is_housing_benefit_lone_parent", period
    )
    disabled = disabled_for_work_condition(benunit, period, parameters)
    full_year = meets_additional_earnings_disregard_conditions(
        benunit, period, parameters, family, disabled
    )
    if period.start.year < 2015:
        return full_year * WEEKS_IN_YEAR
    p = parameters(period).gov.dwp.housing_benefit.means_test.income_disregard
    personal = earnings_component_weeks(benunit, period, parameters, personal=True)
    hours = person("weekly_hours", period)
    weeks = benunit.max((hours >= p.worker_hours_lower) * personal)
    working_age = ~benunit("housing_benefit_pension_age_regulations_apply", period)
    if period.start.year >= 2018:
        return where(full_year, WEEKS_IN_YEAR, working_age * weeks)

    # Until 3 November 2017 (Northern Ireland: 18 September 2018) a couple's
    # applicable amount also had to include the premium or a component
    # (para 17(2)(b)(iv)(aa)). The model takes the wording that held for most
    # of the year.
    couple = working_age & benunit("is_couple", period)
    member = person("is_claimant_or_partner", period)
    works = member & (hours >= p.worker_hours_lower)
    # From 3 April 2017 Northern Ireland's sub-head (bb) let one partner work
    # and the other qualify. Great Britain's did only from 23 June 2017.
    country = benunit.household("country", period)
    either = (
        couple
        & (country == country.possible_values.NORTHERN_IRELAND)
        & (period.start.year == 2017)
        & benunit.any(works)
    )
    qualifies = benunit.any(works & disabled) | (
        either & benunit.any(member & disabled)
    )
    no_premium = couple & ~has_disability_premium(benunit, period)
    nobody = np.zeros_like(disabled)
    other_routes = meets_additional_earnings_disregard_conditions(
        benunit, period, parameters, family, nobody
    )
    component = benunit.max(earnings_component_weeks(benunit, period, parameters))
    return where(
        other_routes | (qualifies & ~no_premium),
        WEEKS_IN_YEAR,
        working_age * where(either | (qualifies & no_premium), component, weeks),
    )


def additional_disregard_amount(benunit, period, parameters):
    """Keep the full annual amount for an externally supplied qualification."""
    p = parameters(period).gov.dwp.housing_benefit.means_test.income_disregard
    weeks = additional_disregard_weeks(benunit, period, parameters)
    return p.worker * where(weeks > 0, weeks, WEEKS_IN_YEAR)


class meets_housing_benefit_additional_earnings_disregard_conditions(Variable):
    value_type = bool
    entity = BenUnit
    label = (
        "meets a work condition for the Housing Benefit additional earnings disregard"
    )
    documentation = (
        "Whether the claimant or partner meets one of the work conditions for "
        "the additional earnings disregard: aged at least 25 and working at "
        "least 30 hours a week; a couple with a child or young person, or a "
        "lone parent, with someone working at least 16 hours; or a disabled "
        "claimant or partner working at least 16 hours. A single claimant's "
        "premium is subject to the limited capability exclusion. A couple's "
        "worker qualifies personally under paragraph 17(2)(b)(v), from 2017-18 "
        "with the decision on work-related activity. Until "
        "2017-18 the couple's applicable amount also had to include the "
        "premium or a component, and in Northern Ireland in 2017-18 one "
        "partner could work and the other qualify. Under the pension-age rules the same "
        "awards count without the premium's age limit (paragraphs 9(2)(b)(iv) "
        "and 5(1)). Working-age claimants and "
        "partners also qualify for their own weeks in either ESA group. "
        "The model omits the Working Tax Credit 30 hour element route "
        "(paragraph 17(2)(a) and 9(2)(a)); beyond the routes above it covers "
        "only a couple whose 30-hour worker is under 25 and whose partner is "
        "aged at least 60 and works 16 hours, and a disability that meets the "
        "Working Tax Credit test but not the disability premium one, and no "
        "tax credit can be claimed for 2025-26 onwards. The 50 plus element "
        "route (paragraph 17(2)(c) and 9(2)(c)) ended with the element on 6 "
        "April 2012. The net earnings test is applied in "
        "housing_benefit_applicable_income_disregard. Only the claimant's and "
        "partner's hours count (is_claimant_or_partner), and the child or "
        "young person test uses the Housing Benefit definition "
        "(is_child_or_young_person_for_housing_benefit)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/17",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/17",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/9",
    )

    def formula(benunit, period, parameters):
        return additional_disregard_weeks(benunit, period, parameters) > 0
