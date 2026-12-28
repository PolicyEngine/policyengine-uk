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
        "year's income unchanged, except that a contributory Employment and "
        "Support Allowance award worked out from entered facts gives way to "
        "the reported one: without last year's income the model can't tell "
        "how much of the award changes the relevant income. Both incomes are "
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
        # A family that entered this year's income keeps it.
        keeps_report = ~entered & benunit.any(
            person("has_assessed_esa_contrib_award", period)
            & person("is_claimant_or_partner", period)
        )
        if keeps_report.any() and not is_supplied_input(
            benunit, "tax_credits_current_year_income", period, current
        ):
            current = where(
                keeps_report, income_with_reported_esa(benunit, period), current
            )
        if not entered.any():
            return current

        net = exact_amount(current)
        # Section 7(3)(a) to (d) together keep the previous year's income
        # within the two disregards of the current year's.
        lowest = net - means_test.income_rise_disregard
        highest = net + means_test.income_fall_disregard
        compared = min_(max_(exact_amount(previous), lowest), highest)
        return where(entered, compared, current)
