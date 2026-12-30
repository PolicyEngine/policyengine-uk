"""Inputs that count only for the tax years they are entered for.

policyengine-core carries an input over to later years, as one array for
everyone. An entry that one family makes for a later year then ends what the
other families entered before it, because the array holds the default for them.
A claim for a tax year must not depend on that, so it is never carried over.
"""

from policyengine_core.periods import YEAR

from policyengine_uk.utils.unrelated_inputs import periods_told_of


def calculate_without_carrying_over(simulation, variable_name, period):
    """Set as a variable's ``calculate_output``. Core carries over an input only
    where that attribute is empty. The value for a year is otherwise the same."""
    return simulation.calculate(variable_name, period)


def entered_for(population, variable_name, period):
    """The entry for ``period``, or the default where there is none.

    Core stores an entry for several years as it stands, and one that starts in
    another month than January as twelve months from there. A calculation for
    one year finds neither. So such an entry is refused, instead of being left
    out without a word."""
    holder = population.get_holder(variable_name)
    periods = holder.get_input_periods(population.simulation.branch_name)
    for stored in periods_told_of(population, variable_name, periods):
        first_day = (stored.start.month, stored.start.day) == (1, 1)
        if stored.unit != YEAR or stored.size != 1 or not first_day:
            raise ValueError(
                f"{variable_name} is entered for {stored}. Enter it for each "
                "tax year by itself, for example 2026."
            )
    return population(variable_name, period)
