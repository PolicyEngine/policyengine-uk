"""The contributed change to rents (gov.contrib.policyengine.economy.rent).

A household's rent and what its members pay the householder are inputs, and
stay as recorded. So do a person's or a family's own rent (personal_rent,
benunit_rent) where they are supplied, or a reform gives them another formula.
The change raises each of them once. A reform's formula must therefore start
from recorded amounts: personal_rent and the model's own formulas give rents
that are raised already.

Who owes which rent is worked out from the recorded amounts, which add up to
the penny, so the change can't alter it. The rents that come out are then
raised.
"""

import numpy as np
from policyengine_core.model_api import add, where

from policyengine_uk.utils.state_pension import _abolished
from policyengine_uk.utils.supplied_inputs import is_supplied_input


def rent_multiplier(population, period):
    """What the change multiplies rents by: 1.1 for an increase of 10%, and
    nothing below zero. Without a change it is the plain number 1, which
    leaves a 32-bit rent in 32 bits, and every result as it was."""
    parameters = population.simulation.tax_benefit_system.parameters(period)
    multiplier = max(0, 1 + parameters.gov.contrib.policyengine.economy.rent)
    return 1 if multiplier == 1 else np.float64(multiplier)


def raised_rent(population, name, period):
    """A rent input after the change."""
    return population(name, period) * rent_multiplier(population, period)


def rent_owed_as_recorded(person, period):
    """Each person's rent before the change, worked out from the inputs."""
    rent = person.household("rent", period)
    share = person.benunit("share_of_household_rent", period)
    household_head = person("is_resolved_household_head", period)
    head_family = person.benunit("benunit_contains_household_head", period)
    holder = where(head_family, household_head, person("is_benunit_head", period))
    # A licence or other permission to occupy is a rent payment (UC Regs
    # 2013 Sch 1 para 2(b); HB Regs 2006 reg 12(1)): boarders and lodgers
    # are liable for what they pay the householder.
    paid_to_householder = add(
        person, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"]
    )
    return rent * share * holder + paid_to_householder


def _model_works_out(population, variable_class, period):
    """Whether the model's own formula gives the variable: no reform puts
    another in its place, neutralizes it or switches it off (gov.abolitions)."""
    simulation = population.simulation
    variable = simulation.tax_benefit_system.get_variable(variable_class.__name__)
    formula = variable.get_formula(period)
    # Core loads variable files as modules of its own, so compare the code.
    return (
        formula is not None
        and formula.__code__ == variable_class.formula.__code__
        and not variable.is_neutralized
        and not _abolished(simulation, variable.name, period)
    )


def _before_change(population, variable_class, period, worked_out):
    """A rent variable before the change: ``worked_out()`` where the model's
    own formula gives it, or its own value where it is supplied or a reform
    replaces, neutralizes or switches off that formula."""
    name = variable_class.__name__
    value = population(name, period)
    multiplier = rent_multiplier(population, period)
    if (
        multiplier == 1
        or is_supplied_input(population, name, period, value)
        or not _model_works_out(population, variable_class, period)
    ):
        return value
    recorded = worked_out().astype(np.float32)
    # A reform can keep the formula and limit whom it is defined for.
    return where((value == 0) & (multiplier > 0), value, recorded)


def recorded_personal_rent(person, period):
    """personal_rent before the change."""
    # Imported here, since the variable's module imports this one.
    from policyengine_uk.variables.household.consumption.personal_rent import (
        personal_rent,
    )

    return _before_change(
        person, personal_rent, period, lambda: rent_owed_as_recorded(person, period)
    )


def recorded_family_rent(benunit, period):
    """benunit_rent before the change."""
    from policyengine_uk.variables.household.consumption.benunit_rent import (
        benunit_rent,
    )

    return _before_change(
        benunit,
        benunit_rent,
        period,
        lambda: benunit.sum(recorded_personal_rent(benunit.members, period)),
    )
