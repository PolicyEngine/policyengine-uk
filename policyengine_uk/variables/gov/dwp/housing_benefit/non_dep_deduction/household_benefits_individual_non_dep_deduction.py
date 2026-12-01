from policyengine_core.taxscales import SingleAmountTaxScale

from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    is_on_legacy_income_related_benefit,
    non_dependant_weekly_gross_income,
)


def _working_deduction_scale(brackets, instant, fixed_amount):
    scale = SingleAmountTaxScale()
    scale.add_bracket(-np.inf, fixed_amount)
    for bracket in brackets[1:]:
        threshold = bracket.threshold(instant)
        amount = bracket.amount(instant)
        if threshold is not None and amount is not None:
            scale.add_bracket(threshold, amount)
    return scale


class household_benefits_individual_non_dep_deduction(Variable):
    value_type = float
    entity = Person
    label = "Housing Benefit individual non-dependent deduction"
    documentation = (
        "The council deducts a fixed amount for non-dependants outside "
        "remunerative work or with income below the first substantive band. "
        "For other non-dependants, the council uses the band containing "
        "their normal gross weekly income, including the lower edge. The "
        "bands use joint income for a claimant or partner of a couple in "
        "the non-dependant's family."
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
        non_dep_deduction = parameters(period).gov.dwp.housing_benefit.non_dep_deduction
        weekly_income = non_dependant_weekly_gross_income(
            person, period, parameters, "housing_benefit_non_dep_gross_income"
        )
        # Reg 6(6), or pension-age reg 6(6): a person on Income Support,
        # income-based JSA or income-related ESA is not in remunerative work.
        in_remunerative_work = (
            person("weekly_hours", period) >= non_dep_deduction.remunerative_work_hours
        ) & ~is_on_legacy_income_related_benefit(person, period)
        # Regulations 74(1)(b) and (2)(a) use the same fixed amount outside
        # remunerative work and below the first substantive income threshold.
        parameters_root = person.simulation.tax_benefit_system.parameters
        brackets = (
            parameters_root.gov.dwp.housing_benefit.non_dep_deduction.amount.brackets
        )
        fixed_amount = brackets[0].amount(period.start) or 0
        working_scale = _working_deduction_scale(brackets, period.start, fixed_amount)
        weekly = where(
            in_remunerative_work, working_scale.calc(weekly_income), fixed_amount
        )
        return weekly * WEEKS_IN_YEAR
