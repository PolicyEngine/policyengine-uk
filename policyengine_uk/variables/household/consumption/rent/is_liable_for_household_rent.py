from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input


def unit_rent_liability(benunit, period):
    """Only an explicit denial rules out liability during a rent-free period."""
    supplied = supplied_input(benunit, "benunit_is_rent_liable", period)
    return np.ones(benunit.count, dtype=bool) if supplied is None else supplied


class is_liable_for_household_rent(Variable):
    value_type = bool
    entity = Person
    label = "Liable for the household's rent"
    documentation = (
        "Whether this person is one of the people liable for the rent of the "
        "household's accommodation. By default these are the claimant and "
        "partner of the household "
        "head's family or a family liable for a share, unless that family "
        "explicitly reports no liability. A nil charge alone does not "
        "remove a tenant."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/24",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12B",
    )

    def formula(person, period, parameters):
        head_family = person.benunit("benunit_contains_household_head", period)
        sharer = person.benunit("liable_for_share_of_household_rent", period)
        # Calculating benunit_is_rent_liable here would read the rent that
        # share_of_household_rent is in the process of dividing.
        benunit = person.simulation.populations["benunit"]
        allowed = unit_rent_liability(benunit, period)
        return (
            person("is_claimant_or_partner", period)
            & (head_family | sharer)
            & benunit.project(allowed)
        )
