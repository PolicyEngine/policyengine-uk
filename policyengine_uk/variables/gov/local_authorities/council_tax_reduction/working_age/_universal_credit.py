"""Universal Credit inputs shared by the working-age assessment."""

from policyengine_uk.model_api import max_


def supplied_universal_credit(benunit, period):
    """Read a supplied award without treating cached simulated payments as inputs."""
    holder = benunit.get_holder("universal_credit")
    if period in holder.get_input_periods(benunit.simulation.branch_name):
        return max_(0, benunit("universal_credit", period))
    return benunit.filled_array(0)
