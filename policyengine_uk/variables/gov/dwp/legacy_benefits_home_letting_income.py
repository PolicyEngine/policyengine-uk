from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import occupied_value
from policyengine_uk.utils.contributed_rent import raised_rent, rent_multiplier
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    in_other_non_liable_family,
    joint_tenant_non_dependant_of_head,
)
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    rent_shared_with_another_family,
)
from policyengine_uk.variables.household.income._householder_rent import (
    disallowed_householder_rent,
    hb_excluded_householder_rent,
)


def pays_disregarded_rent_to_head(benunit, period, *, housing_benefit=False):
    """Payments by the head's own non-dependants under working-age HB and CTR."""
    person = benunit.members
    # HB reg 3(1) and Sch 5 para 21. Where nobody shares the rent, all
    # residence values mean the head's family.
    residence = person.benunit("non_dependant_normally_resides_with", period)
    lives_only_with_others = benunit.project(
        rent_shared_with_another_family(benunit, period)
    ) & (residence == residence.possible_values.OTHER_JOINT_OCCUPIERS)
    if housing_benefit:
        non_dependant = person("is_non_dependant_of_household_head", period)
        disregarded = non_dependant & hb_excluded_householder_rent(person, period)
    else:
        # England's Default Scheme (SI 2012/2886 Sch para 9(3)(a), Sch 8
        # para 25), Scotland's working-age scheme to March 2022 (SSI
        # 2012/303 reg 3(3)(a), Sch 4 para 24) and Wales (WSI 2013/3029
        # reg 9(3)(a), Sch 9 para 25). A relative who pays the applicant
        # can be a CTR non-dependant even on the tenancy.
        disregarded = (
            in_other_non_liable_family(person, period)
            & disallowed_householder_rent(person, period)
        ) | joint_tenant_non_dependant_of_head(person, period)
    return (
        ~person.benunit("benunit_contains_household_head", period)
        & disregarded
        & ~lives_only_with_others
    )


def tax_on_disregarded_non_dependant_rent(
    benunit, period, counted, *, tax=None, housing_benefit=False
):
    """Share of the scheme's rent tax attributable to disregarded receipts."""
    person = benunit.members
    payers = pays_disregarded_rent_to_head(
        benunit, period, housing_benefit=housing_benefit
    )
    if not payers.any():
        return benunit.empty_array()
    paid = add(person, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"])
    disregarded = person.household.sum(paid * payers) * rent_multiplier(person, period)
    receipts = person("rent_a_room_receipts", period)
    head = person("is_resolved_household_head", period) & counted
    # The rules do not specify how to split the tax on mixed receipts.
    # Allocate it in proportion to gross payments, before weekly disregards.
    fraction = np.divide(
        disregarded,
        receipts,
        out=np.zeros_like(receipts),
        where=head & (receipts > 0),
    )
    if tax is None:
        # Legacy earnings deductions already include extra tax caused by pay.
        tax = person("rent_a_room_income_tax_without_earnings", period)
    return benunit.sum(tax * np.clip(fraction, 0, 1))


def home_letting_income(
    benunit, period, parameters, counted, pension_age, disregard_non_dependants=None
):
    """Annual rent the `counted` members receive for letting part of their
    home, after the weekly disregards: the pension-age amounts where
    `pension_age` holds, else the working-age ones.

    Rent from a sub-tenant outside the household (sublet_income) counts less
    the sub-tenant disregard for one occupier. Where the household head is
    one of the `counted` members, what boarders and lodgers in the household
    pay the head counts too, less the board and lodging disregard for each
    boarder and the lodger disregard: per person at pension age, and per
    lodger family at working age.
    """
    p = parameters(period).gov.dwp.legacy_means_tests
    sub_tenant = p.sub_tenant_rent_disregard
    board = p.board_and_lodging_disregard
    person = benunit.members

    weekly_sublet = (
        benunit.sum(person("sublet_income", period) * counted) / WEEKS_IN_YEAR
    )
    sublet_disregard = where(
        pension_age, sub_tenant.pension_age, sub_tenant.working_age
    )
    counted_sublet = max_(0, weekly_sublet - sublet_disregard)

    # Boarders and lodgers are household members outside the household
    # head's benefit unit; what each pays counts where the head is one of the
    # counted members.
    head = person("is_resolved_household_head", period)
    pays_head = ~person.benunit("benunit_contains_household_head", period)
    if disregard_non_dependants is not None:
        pays_head = pays_head & ~disregard_non_dependants
    boarder = (
        raised_rent(person, "rent_paid_as_boarder", period) / WEEKS_IN_YEAR * pays_head
    )
    lodger = (
        raised_rent(person, "rent_paid_as_lodger", period) / WEEKS_IN_YEAR * pays_head
    )
    counted_board = (1 - board.excess_rate) * max_(0, boarder - board.amount)
    counted_lodger_pension_age = max_(0, lodger - sub_tenant.pension_age)
    family_lodger = person.benunit.sum(lodger)
    family_share = np.divide(
        lodger,
        family_lodger,
        out=np.zeros_like(lodger),
        where=family_lodger > 0,
    )
    counted_lodger_working_age = (
        max_(0, family_lodger - sub_tenant.working_age) * family_share
    )
    household = person.household
    from_occupiers = where(
        pension_age,
        benunit.max(household.sum(counted_board + counted_lodger_pension_age)),
        benunit.max(household.sum(counted_board + counted_lodger_working_age)),
    )
    from_occupiers = occupied_value(benunit, from_occupiers)
    # Each household has one resolved household head.
    head_share = benunit.any(head & counted)
    return (counted_sublet + from_occupiers * head_share) * WEEKS_IN_YEAR


class legacy_benefits_home_letting_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Rent from letting part of the home counted in the legacy means tests"
    documentation = (
        "Rent the claimant and any partner receive for letting part of the home "
        "they live in, after the weekly disregards. The legacy means tests treat "
        "other income derived from capital, such as rent from other property, "
        "interest and dividends, as capital, but the home is disregarded "
        "capital, so rent for part of it stays income. Three sources count. "
        "(1) Rent from a sub-tenant outside the household (sublet_income), less "
        "the sub-tenant disregard; the data give one annual amount and no count "
        "of occupiers, so the model assumes one. (2) Rent from lodgers in the "
        "household, paid to the household head, less the same disregard: per "
        "person for claimants over the qualifying age for State Pension Credit, "
        "whose rules disregard 'the amount paid by that person', and per lodger "
        "family for working-age claimants, whose rules aggregate payments by "
        "'that person or a member of his family'. (3) Payments for board and "
        "lodging, paid to the household head, less the board and lodging "
        "disregard for each boarder: the first £20 a week and half the excess. "
        "The pension-age amounts apply when the claimant or partner is over "
        "State Pension age, which stands in for the qualifying age for State "
        "Pension Credit; the sub-tenant amounts have been equal since April "
        "2008. The calculation is annual, so a year with an April change uses "
        "the amount in force at the start of the year. Rent the household head "
        "receives counts here only where the head is the benefit unit's "
        "claimant or partner. council_tax_reduction_home_letting_income "
        "applies the same rules to the council tax reduction applicant and "
        "partner, with that scheme's own pension-age test."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/19",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/20",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/22",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/42",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/29",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/5/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/5/paragraph/10",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/15",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/IV/paragraph/8",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/IV/paragraph/9",
    ]

    def formula(benunit, period, parameters):
        person = benunit.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        pension_age = benunit.any(person("is_SP_age", period) & claimant_or_partner)
        return home_letting_income(
            benunit, period, parameters, claimant_or_partner, pension_age
        )
