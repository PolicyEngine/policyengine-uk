from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    is_on_legacy_income_related_benefit,
    non_dependant_weekly_gross_income,
)


class household_benefits_individual_non_dep_deduction(Variable):
    value_type = float
    entity = Person
    label = "Housing Benefit individual non-dependent deduction"
    documentation = (
        "For a non-dependant in remunerative work, the council deducts the amount for the band "
        "containing their normal gross weekly income (a couple's joint income "
        "for a claimant or partner of the non-dependant's family); bands "
        "include their lower edge. The council deducts the highest amount when the income has not been shown. For a non-dependant outside remunerative work, "
        "including one on Income Support, income-based JSA or income-related "
        "ESA (reg 6(6)), the council deducts the lowest amount. The household "
        "deduction applies each rent claimant's scheme and rate date."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "housing_benefit_individual_non_dep_deduction_eligible"
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/6",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/6",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.non_dep_deduction

        income, remunerative_work, shown = hb_non_dep_band_inputs(
            person, period, parameters
        )
        return (
            hb_weekly_non_dep_deduction(p.amount, income, remunerative_work, shown)
            * WEEKS_IN_YEAR
        )


def hb_non_dep_band_inputs(person, period, parameters):
    income = non_dependant_weekly_gross_income(
        person, period, parameters, "housing_benefit_non_dep_gross_income"
    )
    p = parameters(period).gov.dwp.housing_benefit.non_dep_deduction
    # Regulation 6(6) excludes recipients of specified legacy benefits.
    remunerative_work = (
        person("weekly_hours", period) >= p.remunerative_work_hours
    ) & ~is_on_legacy_income_related_benefit(person, period)
    return (
        income,
        remunerative_work,
        person("housing_benefit_non_dep_income_is_shown", period),
    )


def hb_weekly_non_dep_deduction(scale, income, remunerative_work, shown, ni_band=None):
    banded = scale.calc(income)
    if ni_band:
        in_ni_band = (income >= scale.thresholds[3]) & (income < scale.thresholds[4])
        banded = where(in_ni_band, ni_band, banded)
    return where(
        remunerative_work,
        where(shown, banded, scale.amounts[-1]),
        scale.amounts[0],
    )
