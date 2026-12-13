from policyengine_uk.model_api import *


def householder_rent_facts_known(person, period):
    """A supplied fact for the person or their claimant partner."""
    relationship = person("householder_relationship", period)
    agreement = person("householder_rent_agreement_type", period)
    known = (relationship != relationship.possible_values.UNKNOWN) | (
        agreement != agreement.possible_values.UNKNOWN
    )
    claimant = person("is_claimant_or_partner", period)
    return known | (claimant & person.benunit.any(known & claimant))


def close_relative_of_householder(person, period):
    relationship = person("householder_relationship", period)
    close = relationship == relationship.possible_values.CLOSE_RELATIVE
    claimant = person("is_claimant_or_partner", period)
    return close | (claimant & person.benunit.any(close & claimant))


def commercial_payer_to_householder(person, period):
    """Commercial occupation, retaining the existing assumption for unknowns."""
    payer = person("pays_rent_to_householder", period)
    agreement = person("householder_rent_agreement_type", period)
    types = agreement.possible_values
    noncommercial = agreement == types.NON_COMMERCIAL
    paid = add(person, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"])
    claimant = person("is_claimant_or_partner", period)
    # An inferred partner shares the payer's agreement. A separately supplied
    # agreement takes precedence over this existing couple-room convention.
    inherited = (
        (agreement == types.UNKNOWN)
        & (paid <= 0)
        & claimant
        & person.benunit.any(noncommercial & claimant & (paid > 0))
    )
    return payer & ~noncommercial & ~inherited


def hb_ctr_commercial_payer(person, period):
    # HB reg3(3),reg9(1)(a/b); CTR reg9(3)(a), and national equivalents.
    return commercial_payer_to_householder(
        person, period
    ) & ~close_relative_of_householder(person, period)


def commercial_close_relative_payer(person, period):
    """The commercial payers HB counts as non-dependants but UC excludes."""
    return commercial_payer_to_householder(
        person, period
    ) & close_relative_of_householder(person, period)


def disallowed_householder_rent(person, period):
    # UC reg25,Sch2para5 and HB reg9(1)(a/b) bar the payer's own support.
    return person("pays_rent_to_householder", period) & (
        ~commercial_payer_to_householder(person, period)
        | close_relative_of_householder(person, period)
    )


def uc_disallowed_householder_rent(person, period):
    """UC also bars rent owed to a responsible child's close relative."""
    relationship = person("householder_relationship", period)
    claimant = person("is_claimant_or_partner", period)
    responsible_child = (
        person("is_child_or_qualifying_young_person_for_universal_credit", period)
        & ~claimant
    )
    child_relative = person.benunit.any(
        responsible_child
        & (relationship == relationship.possible_values.CLOSE_RELATIVE)
    )
    # GB and NI UC Schedule 2 paragraph 5(1)(c)(iii).
    return disallowed_householder_rent(person, period) | (
        person("pays_rent_to_householder", period) & claimant & child_relative
    )


def is_joint_tenant(benunit, period):
    """A family sharing the landlord's rent with the household head."""
    sharer = benunit("liable_for_share_of_household_rent", period) | (
        benunit("share_of_household_rent", period) > 0
    )
    return sharer & ~benunit("benunit_contains_household_head", period)


def only_landlord_rent_remains(benunit, period, barred):
    """A joint tenant whose householder liabilities are all excluded."""
    payer = benunit.members("pays_rent_to_householder", period)
    return (
        is_joint_tenant(benunit, period)
        & benunit.any(barred)
        & benunit.all(~payer | barred)
    )


def rent_after_householder_liability_test(benunit, period, barred=None):
    """Remove a barred liability without changing the gross expenses.

    Explicit personal and family rent amounts retain their usual precedence.
    Reserve the joint tenant's rent before apportioning any remaining family
    total using the personal expenses. Programme eligible rent can be supplied
    directly.
    """
    person = benunit.members
    gross = benunit("benunit_rent", period)
    if barred is None:
        barred = disallowed_householder_rent(person, period)
    if not barred.any():
        return gross
    # HB reg 9 and UC Sch 2 bar what is owed, including arrears. As in
    # personal_rent, a sharer's landlord rent sits on the family's head.
    share = benunit("share_of_household_rent", period)
    landlord_rent = where(
        benunit("benunit_contains_household_head", period),
        0,
        max_(0, share * benunit.household("rent", period)),
    )
    personal = max_(
        0,
        person("personal_rent", period)
        - benunit.project(landlord_rent) * person("is_benunit_head", period),
    )
    total = benunit.sum(personal)
    disallowed = benunit.sum(personal * barred)
    payer = person("pays_rent_to_householder", period)
    only_barred_payers = benunit.any(payer) & benunit.all(~payer | barred)
    fraction = np.divide(disallowed, total, out=np.zeros_like(total), where=total > 0)
    # A supplied family amount may have no person-level expense allocation.
    fraction = where((total <= 0) & only_barred_payers, 1, fraction)
    excluded = max_(0, gross - landlord_rent) * fraction
    return where(benunit.any(barred), max_(0, gross - excluded), gross)


def householder_housing_claim_allowed(benunit, period, rent_variable, barred=None):
    if barred is None:
        barred = disallowed_householder_rent(benunit.members, period)
    return ~(benunit.any(barred) & (benunit(rent_variable, period) <= 0))
