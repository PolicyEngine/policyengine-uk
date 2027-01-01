"""Keep carried interest, and the tax on it, out of the means tests."""

import numpy as np


def assessed_without_carried_interest(population, period, variable):
    """The value of ``variable`` if nobody had carried interest taxed as
    income, or None where nobody has any.

    The means tests do not count carried interest, which they treated as a
    capital gain before it became trading income for tax in 2026-27. They
    deduct tax only on the income they count, so an assessment of income
    leaves out both. It calls this first and returns the result if there is
    one: working the assessment out again with no such profits also undoes
    their effect on the Personal Allowance, the rate bands and Class 4.
    """
    from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
        person_variable_with_inputs,
        reads_variables_only,
    )

    simulation = population.simulation
    people = simulation.populations["person"]
    if not np.any(people("carried_interest_profits", period) > 0):
        return None
    key = population.entity.key

    @reads_variables_only
    def assess(person, period):
        return person.simulation.populations[key](variable, period)

    return person_variable_with_inputs(
        simulation,
        period,
        {"carried_interest_profits": np.zeros(people.count)},
        assess,
        recalculate=(variable,),
    )
