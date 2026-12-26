from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class share_of_domestic_rates(Variable):
    value_type = float
    entity = BenUnit
    label = "Family's share of household domestic rates"
    definition_period = YEAR
    unit = "/1"
    # When another family supplies a share, core fills omitted rows with
    # this value instead of evaluating the formula for those rows.
    default_value = -1.0
    reference = "https://www.legislation.gov.uk/nisr/2017/184/regulation/11"
    documentation = (
        "Enter each liable family's fraction of the rates bill. Shares for "
        "the home should sum to one. Enter zero for a non-liable family. "
        "A sole family defaults to the full bill. Shared homes need explicit "
        "shares, or rent shares for joint tenants."
    )

    def formula(benunit, period, parameters):
        return default_rates_share(benunit, period)


def default_rates_share(benunit, period):
    person = benunit.members
    families = benunit.max(person.household.sum(benunit.members_position == 0))
    rent = benunit("share_of_household_rent", period)
    tenure = benunit.household("tenure_type", period)
    tenants = (tenure != tenure.possible_values.OWNED_OUTRIGHT) & (
        tenure != tenure.possible_values.OWNED_WITH_MORTGAGE
    )
    entered = is_supplied_input(benunit, "share_of_household_rent", period, rent)
    return where(families == 1, 1, where(tenants & entered, rent, 0))
