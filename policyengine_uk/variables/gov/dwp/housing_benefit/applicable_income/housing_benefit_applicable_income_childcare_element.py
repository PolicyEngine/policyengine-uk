from datetime import date

from policyengine_uk.model_api import *
from policyengine_uk.utils.assessed_esa_award import assessed_award_weeks
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.dwp.housing_benefit.num_relevant_children_for_housing_benefit_childcare import (
    childcare_periods,
    disability_award,
    september_monday,
)
from policyengine_uk.variables.gov.dwp.num_disabled_claimants_or_partners_for_legacy_benefits import (
    meets_legacy_disability_premium_condition,
)


def incapacitated_partner(person, period, parameters):
    """Regulation 28(11). Require evidence about this particular partner."""
    support, work, _ = assessed_award_weeks(person, period)
    # The model otherwise imputes support for a reported award of unknown phase.
    component = person("esa_includes_support_component", period)
    reported = component & is_supplied_input(
        person, "esa_includes_support_component", period, component
    )
    confirmed = person.benunit("housing_benefit_has_main_phase_esa", period) & person(
        "is_housing_benefit_claimant", period
    )
    esa = person("has_own_esa_award", period) & (
        reported | confirmed | (support + work > 0)
    )
    return (
        esa
        | disability_award(person, period, parameters)
        | meets_legacy_disability_premium_condition(person, period, parameters)
        | (person("attendance_allowance", period) > 0)
        | (person("sda", period) > 0)
        | (
            (person("incapacity_benefit", period) > 0)
            & (person("incapacity_benefit_long_term", period) == 1)
        )
        | person("limited_capability_for_work_for_196_days", period)
        | person("is_hospital_patient_for_over_52_weeks", period)
    )


def childcare_work_condition(benunit, period, parameters):
    person = benunit.members
    adult = person("is_claimant_or_partner", period)
    hours = person("weekly_hours", period)
    threshold = parameters(period).gov.dwp.housing_benefit.non_dep_deduction
    worker = adult & (hours >= threshold.remunerative_work_hours)
    # When nobody reports hours, retain pre-assessed childcare eligibility.
    unknown = ~benunit.any(adult & (hours > 0))
    other = adult & ~worker & benunit.project(benunit.any(worker))
    if period.start.year >= 2015 and other.any():
        other = other & ~incapacitated_partner(person, period, parameters)
    return unknown | (benunit.any(worker) & ~benunit.any(other))


def hb_capped_childcare_charges(benunit, period, parameters):
    """Cap the annual rate separately on either side of the September cutoff."""
    person = benunit.members
    expenses = max_(person("childcare_expenses", period), 0)
    if not expenses.any():
        return benunit.sum(expenses)
    name = "num_relevant_children_for_housing_benefit_childcare"
    count = benunit(name, period)
    p = parameters(period).gov.dwp.tax_credits.working_tax_credit.elements

    def capped(cost, children):
        cap = where(children > 1, p.childcare_2, p.childcare_1)
        return where(children > 0, min_(cost, cap * WEEKS_IN_YEAR), 0)

    before, after = childcare_periods(person, period, parameters)
    adult = person("is_claimant_or_partner", period)
    parent_cost = benunit.sum(adult * expenses)

    def rate(eligible):
        paid = benunit.sum(eligible & (expenses > 0))
        children = where(parent_cost > 0, benunit.sum(eligible), paid)
        cost = benunit.sum((adult | eligible) * expenses)
        return capped(cost, children)

    year = period.start.year
    end = date(year, 9, september_monday(year))
    # Reg 2: benefit weeks start on Mondays. Count those starting on or
    # after 6 April and strictly before the cutoff (itself a Monday).
    weeks = (end - date(year, 4, 6)).days // 7
    first = rate(before)
    last = rate(after)
    charge = last + (first - last) * weeks / WEEKS_IN_YEAR
    if is_supplied_input(benunit, name, period, count):
        # A pre-assessed count can stand in for missing family members.
        charge = where(count > 0, capped(benunit.sum(expenses), count), charge)
    return where(childcare_work_condition(benunit, period, parameters), charge, 0)


class housing_benefit_applicable_income_childcare_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit applicable income childcare element"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Constant weekly costs through the Sunday before the first September "
        "Monday following birthday 15 or 16. Count paid children for the cap. "
        "Where a parent reports costs, assume care for all eligible children. "
        "Use weekly hours and evidenced partner incapacity. With no positive "
        "hours assume the work test met. Provider, exclusions, leave, prison "
        "and unobserved incapacity or continuation cases remain open in "
        "https://github.com/PolicyEngine/policyengine-uk/issues/2236. "
        "Remaining earnings plus WTC and CTC limit the annual deduction."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/27",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/30",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/24",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
    )

    def formula(benunit, period, parameters):
        return min_(
            hb_capped_childcare_charges(benunit, period, parameters),
            benunit("housing_benefit_childcare_earnings_limit", period),
        )
