from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class uc_qualifying_ordinary_rent(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Qualifying ordinary rent of the benefit unit for Universal Credit"
    documentation = (
        "The benefit unit’s rent liability apart from board and lodging, "
        "before Universal Credit social rent apportionment, caps or deductions. "
        "It covers qualifying accommodation the benefit unit is liable for "
        "and occupies, subject to the excluded resident relative rule. "
        "For rent inferred from the household amount, the common rent is "
        "allocated among those liable for the qualifying payment."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/26",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        unit_rent = benunit("benunit_rent", period)
        board_or_lodging = add(
            benunit, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"]
        )
        ordinary_rent = max_(unit_rent - board_or_lodging, 0)
        qualifies = (
            benunit("benunit_is_rent_liable", period)
            & benunit("uc_occupies_rented_accommodation", period)
            & ~benunit("uc_ordinary_rent_payee_is_excluded_relative", period)
            & ~benunit("in_specified_or_temporary_accommodation", period)
        )
        # Reallocate only model-derived common rent. A supplied unit amount
        # describes that unit’s liability even when household rent is present.
        if not is_supplied_input(benunit, "benunit_rent", period, unit_rent):
            liable = person("is_liable_for_household_rent", period)
            qualifying_payers = liable & benunit.project(
                qualifies & (ordinary_rent > 0)
            )
            unit_payers = benunit.sum(qualifying_payers)
            household_payers = benunit.value_from_first_person(
                person.household.sum(qualifying_payers)
            )
            nominal_payers = benunit.value_from_first_person(
                person.household.sum(liable)
            )
            household_rent = benunit.value_from_first_person(
                person.household("rent", period)
            )
            ordinary_rent = where(
                (household_rent > 0)
                & (unit_payers > 0)
                & (household_payers < nominal_payers),
                household_rent * unit_payers / max_(household_payers, 1),
                ordinary_rent,
            )
        return where(qualifies, ordinary_rent, 0)
