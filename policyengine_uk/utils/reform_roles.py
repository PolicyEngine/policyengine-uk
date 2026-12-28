"""Claimant and partner for reforms assessed on the couple's joint income."""

import numpy as np

from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.unrelated_inputs import entered_in_period


def entered(population, name, period):
    return entered_in_period(population, name, period)


def reform_roles(person, period):
    """Return couple members and which families supplied their own roles.

    Keep explicit false entries. Only infer roles for a whole benefit unit
    that supplied none, without changing inputs seen by current-law formulas.
    """
    name = "is_claimant_or_partner"
    roles = person(name, period)
    if not entered(person, name, period):
        return roles, np.zeros(person.count, dtype=bool)
    supplied = person.benunit.any(split_amount_rows(person, name, period, roles))
    if supplied.all():
        return roles, supplied
    system = person.simulation.tax_benefit_system
    infer = system.variables[name].get_formula(period)
    inferred = infer(person, period, system.parameters)
    return np.where(supplied, roles, inferred), supplied
