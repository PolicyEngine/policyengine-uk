"""Award tests shared by the disability benefit gateways."""

from policyengine_uk.utils.supplied_inputs import stored_as_input


def positive_award(person, period, benefit):
    """Respect supplied totals and reforms, including neutralised awards."""
    positive = person(benefit, period) > 0
    if benefit not in ("dla", "pip"):
        return positive
    variable = person.simulation.tax_benefit_system.get_variable(benefit)
    components = ["dla_sc", "dla_m"] if benefit == "dla" else ["pip_dl", "pip_m"]
    if (
        variable.is_neutralized
        or variable.adds != components
        or variable.defined_for
        or variable.get_formula(period)
        or stored_as_input(person, benefit, period)
    ):
        return positive
    # A malformed negative component cannot cancel the other entitlement.
    return (person(components[0], period) > 0) | (person(components[1], period) > 0)
