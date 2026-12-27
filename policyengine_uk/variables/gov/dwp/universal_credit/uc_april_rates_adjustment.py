from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.utils.uc_assessment_periods import (
    FIRST_YEAR,
    award_is_entered,
    rise_since_last_year,
)
from policyengine_uk.utils.uc_award_periods import (
    has_a_reduction_of_another_years_scheme,
)

# Amounts with one rate, and where that rate is.
ELEMENTS = {
    "uc_individual_disabled_child_element": "elements.child.disabled.amount",
    "uc_individual_severely_disabled_child_element": (
        "elements.child.severely_disabled.amount"
    ),
    "uc_LCWRA_element": "elements.disabled.amount",
    "uc_carer_element": "elements.carer.amount",
}


class uc_april_rates_adjustment(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit first assessment period at last year's rates"
    documentation = (
        "What the maximum amount loses because the first assessment period of "
        "2021-22, which began on 6 April 2021, still has the rates of 2020-21: "
        "the new ones are for periods that begin on or after 12 April. It is "
        "2.54 pounds for a couple and 1.25 for each child, for example. Only "
        "2021-22 is worked out by assessment period, so other years, which "
        "start the new rates on 6 April too, have none. Nor does a year in "
        "which the award is an input, or a rate that a reform of the year "
        "changes, which applies all year, or a home in Oxford that keeps one test "
        "for the year (uc_counts_the_whole_year)."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "is_uc_eligible"
    reference = (
        "https://www.legislation.gov.uk/uksi/2021/162/article/33/made",
        "https://www.legislation.gov.uk/nisr/2021/82/made",
    )

    def formula(benunit, period, parameters):
        if period.start.year < FIRST_YEAR:
            return benunit.empty_array()
        p = parameters(period).gov.dwp.universal_credit

        def rate_and_rise(path, included=None):
            rate = p
            for name in path.split("."):
                rate = rate[name]
            return rate, rise_since_last_year(period, rate, path, included)

        children = {
            path: rate_and_rise(path)
            for path in ("elements.child.first.higher_amount", "elements.child.amount")
        }
        # Last year's standard allowance included the coronavirus increase, and
        # the first period of this year has it on top of the allowance.
        increase = "standard_allowance.temporary_increase.amount"
        allowances = {
            name: rate_and_rise(f"standard_allowance.amount.{name}", increase)
            for name in p.standard_allowance.amount
        }
        elements = {name: rate_and_rise(path) for name, path in ELEMENTS.items()}
        found = [*children.values(), *allowances.values(), *elements.values()]
        if not any(rise for _, rise in found) or award_is_entered(benunit, period):
            return benunit.empty_array()

        claimant_type = benunit("uc_standard_allowance_claimant_type", period)
        rise = sum(
            (claimant_type == claimant_type.possible_values[name]) * gained
            for name, (_, gained) in allowances.items()
        )
        element = benunit.members("uc_individual_child_element", period)
        gains = select(
            [
                np.isclose(element, rate * MONTHS_IN_YEAR)
                for rate, _ in children.values()
            ],
            [gained for _, gained in children.values()],
            default=0,
        )
        rise = rise + benunit.sum(gains)
        for name, (rate, gained) in elements.items():
            if gained:
                months = add(benunit, period, [name]) / rate / MONTHS_IN_YEAR
                rise = rise + months * gained
        # A higher contribution from a non-dependant lowers the amount. A
        # housing costs element that is an input already has it off, and
        # uc_non_dep_receives_pension_credit enters one to end a cycle.
        housing = benunit("uc_housing_costs_element", period)
        rate, gained = rate_and_rise("elements.housing.non_dep_deduction.amount")
        entered = is_supplied_input(
            benunit, "uc_housing_costs_element", period, housing
        )
        if gained and not entered:
            contributions = benunit("uc_non_dep_deductions", period)
            months = contributions / rate / MONTHS_IN_YEAR
            rise = rise - (housing > 0) * months * gained
        one_year = has_a_reduction_of_another_years_scheme(benunit, period, parameters)
        return where(one_year, 0, -rise)
