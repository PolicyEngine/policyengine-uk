"""Pay as it was entered, before any change that the model or a branch makes."""

from policyengine_uk.utils.supplied_inputs import is_supplied_input


def entered_employment_income(person, period):
    """Employment income before a behavioural response or a marginal rise in pay.

    Pay entered as ``employment_income`` itself is read from the simulation that
    a branch was made from: marginal_tax_rate enters its rise there, on the
    branch. A branch that holds only some of the people reads its own."""
    source = person.simulation
    while getattr(source, "parent_branch", None) is not None:
        source = source.parent_branch
    entered_for = source.populations["person"]
    if entered_for.count != person.count:
        source, entered_for = person.simulation, person
    pay = source.get_array("employment_income", period)
    if pay is not None and is_supplied_input(
        entered_for, "employment_income", period, pay
    ):
        return pay
    return person("employment_income_before_lsr", period)
