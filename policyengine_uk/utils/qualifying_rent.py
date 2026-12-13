from policyengine_uk.model_api import Enum, add, max_, min_, where


class RentLiabilityStatus(Enum):
    INFERRED = "Infer from household rent or board and lodging"
    LIABLE = "Qualifying actual liability"
    TREATED_AS_LIABLE = "Treated as liable"
    TREATED_AS_NOT_LIABLE = "Treated as not liable"


def has_qualifying_rent_liability(person, period, status_variable):
    status = person(status_variable, period)
    statuses = status.possible_values
    inferred_liability = person("is_liable_for_household_rent", period) | person(
        "pays_rent_to_householder", period
    )
    return where(
        status == statuses.INFERRED,
        inferred_liability,
        status != statuses.TREATED_AS_NOT_LIABLE,
    )


def qualifying_rent(benunit, period, liability_variable):
    person = benunit.members
    qualifying = person(liability_variable, period)
    claimant_or_partner = person("is_claimant_or_partner", period)
    board_or_lodging = add(
        person, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"]
    )
    gross_rent = max_(0, benunit("benunit_rent", period))
    direct_rent_in_unit = max_(0, gross_rent - benunit.sum(board_or_lodging))

    # The gross bill is already allocated between survey units. A contract's
    # payers retain their shares even if the scheme treats them as non-liable.
    household_payer = person("is_liable_for_household_rent", period) | (
        qualifying & ~person("pays_rent_to_householder", period)
    )
    qualifying_household_payers = benunit.sum(
        household_payer & qualifying & claimant_or_partner
    )
    household_share = direct_rent_in_unit * (
        qualifying_household_payers / max_(1, benunit.sum(household_payer))
    )
    qualifying_board_or_lodging = benunit.sum(
        board_or_lodging * (qualifying & claimant_or_partner)
    )
    return min_(gross_rent, household_share + qualifying_board_or_lodging)
