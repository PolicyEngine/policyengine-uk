from policyengine_uk.model_api import *
from policyengine_uk.utils.contributed_rent import rent_multiplier


class rent_from_boarders_and_lodgers(Variable):
    value_type = float
    entity = Person
    label = "rent received from boarders and lodgers"
    documentation = (
        "Rent the household head (is_resolved_household_head) receives from "
        "boarders and lodgers: the rent paid as a boarder or lodger by "
        "household members outside the head's benefit unit. The "
        "Family Resources Survey records this rent only on the payer. It is a transfer within the household, so "
        "household income measures do not include it; it enters income tax "
        "as rent-a-room receipts and the legacy means tests through the "
        "home-letting income."
    )
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        paid = add(person, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"])
        head = person("is_resolved_household_head", period)
        in_head_benunit = person.benunit("benunit_contains_household_head", period)
        paid_to_head = person.household.sum(paid * ~in_head_benunit)
        return where(head, paid_to_head, 0) * rent_multiplier(person, period)
