from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.supplied_inputs import is_supplied_input


def income_with_reported_esa(benunit, period):
    """The current year's income as if no contributory Employment and Support
    Allowance were worked out from entered facts.

    It is worked out again in a branch, not by swapping one amount for the
    other, because the allowance also decides which carer benefits are paid (SI
    1979/597 reg 12).
    """
    simulation = benunit.simulation
    # get_branch returns an existing branch of that name, or this simulation
    # if it has that name, so take a name in use by neither.
    name = "tax_credits_reported_esa"
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    try:
        branch.set_input(
            "esa_contrib_use_assessed_award",
            period,
            benunit.members.filled_array(False),
        )
        # Through the population, so a microsimulation returns an
        # unweighted array.
        return branch.populations[benunit.entity.key](
            "tax_credits_current_year_income", period
        )
    finally:
        simulation.branches.pop(name, None)


class tax_credits_relevant_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Relevant income for Tax Credits"
    documentation = (
        "The income a tax credit award is based on (TCA 2002 s.7(3)), before "
        "s.7(2) lifts the income test. It is the previous year's income where "
        "the current year's is no more than the rise disregard above it or "
        "the fall disregard below it. After a bigger rise it is the current "
        "year's income less the rise disregard, and after a bigger fall the "
        "current year's plus the fall disregard. Where "
        "tax_credits_previous_year_income is not entered, it is the current "
        "year's income unchanged except for calculated contributory ESA. "
        "For 2015-16 to 2024-25 the model treats that award as the rise "
        "unless current income is entered directly. Outside those years it "
        "uses reported ESA instead. Both incomes are "
        "after grossed-up Gift Aid and gross member pension contributions."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/21/section/7",
        "https://www.legislation.gov.uk/uksi/2002/2006/regulation/3",
        "https://www.legislation.gov.uk/uksi/2002/2008/regulation/5",
    )

    def formula(benunit, period, parameters):
        means_test = parameters(period).gov.dwp.tax_credits.means_test
        current = benunit("tax_credits_current_year_income", period)
        previous = benunit("tax_credits_previous_year_income", period)
        entered = previous >= 0

        person = benunit.members
        assessed = person("has_assessed_esa_contrib_award", period) & person(
            "is_claimant_or_partner", period
        )
        missing = ~entered & benunit.any(assessed)
        compare_award = 2015 <= period.start.year <= 2024
        if missing.any() and compare_award:
            award = benunit.sum(
                exact_amount(person("esa_contrib_calculated", period)) * assessed
            )
            missing = missing & (award > 0) & (current > 0)
        if missing.any() and not is_supplied_input(
            benunit, "tax_credits_current_year_income", period, current
        ):
            if compare_award:
                # Only the calculated award is assumed to be new. Ignore
                # one rise per claim, even if both partners receive ESA.
                ignored = min_(award, means_test.income_rise_disregard)
                fallback = max_(0, exact_amount(current) - ignored)
            else:
                fallback = income_with_reported_esa(benunit, period)
            current = where(missing, fallback, current)
        if not entered.any():
            return current

        net = exact_amount(current)
        # Section 7(3)(a) to (d) together keep the previous year's income
        # within the two disregards of the current year's.
        lowest = net - means_test.income_rise_disregard
        highest = net + means_test.income_fall_disregard
        compared = min_(max_(exact_amount(previous), lowest), highest)
        return where(entered, compared, current)
