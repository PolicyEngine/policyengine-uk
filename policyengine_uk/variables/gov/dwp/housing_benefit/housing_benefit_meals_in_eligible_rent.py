from policyengine_core.enums import EnumArray
from policyengine_uk.model_api import *
from policyengine_uk.variables.household.consumption.rent.meals_included_in_rent import (
    MealsIncludedInRent,
)
from policyengine_uk.variables.household.income._householder_rent import (
    hb_excluded_householder_rent,
)


class housing_benefit_meals_in_eligible_rent(Variable):
    value_type = Enum
    possible_values = MealsIncludedInRent
    default_value = MealsIncludedInRent.NONE
    entity = Person
    label = "Meals provided to this person under rent eligible for Housing Benefit"
    documentation = (
        "Defaults to meals_included_in_rent for the claimant, partner and "
        "dependent children or young people. When a board "
        "agreement is excluded, its meals are excluded for that boarder, "
        "and for the whole family if no board remains. Supply the meals "
        "actually covered for each person if a separate tenancy provides "
        "meals or the agreements cover different family members."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/1/paragraph/2",
    )

    def formula(person, period, parameters):
        meals = person.benunit("meals_included_in_rent", period)
        # A lodging payment is for accommodation alone. If meals are
        # specified and nothing is paid, attribute them to the outstanding
        # agreement with the head, just as for paid board.
        agreement = person("householder_rent_agreement_type", period)
        unpaid = (
            (agreement != agreement.possible_values.UNKNOWN)
            & person("pays_rent_to_householder", period)
            & (person("rent_paid_as_lodger", period) <= 0)
        )
        board = (person("rent_paid_as_boarder", period) > 0) | unpaid
        claimant = person("is_claimant_or_partner", period)
        family = claimant | person(
            "is_child_or_young_person_for_legacy_benefits", period
        )
        excluded = board & (~claimant | hb_excluded_householder_rent(person, period))
        no_board_left = person.benunit.any(excluded) & ~person.benunit.any(
            board & ~excluded
        )
        return EnumArray(
            where(
                ~family | excluded | no_board_left,
                meals.possible_values.NONE.index,
                meals,
            ).astype(np.int16),
            meals.possible_values,
        )
