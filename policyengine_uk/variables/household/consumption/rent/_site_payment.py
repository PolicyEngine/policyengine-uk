"""Who owes the payment for the site or mooring of a home the family owns."""

from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.utils.tenure import is_renting_tenure
from policyengine_uk.variables.household.consumption.rent.liable_for_share_of_household_rent import (
    shares_rent_with_head,
)

LODGING_PAYMENTS = ("rent_paid_as_boarder", "rent_paid_as_lodger")


def _is_supplied(population, variable, period):
    """Whether ``variable`` is supplied for the period, without calculating it."""
    stored = population.get_holder(variable).get_array(
        period, population.simulation.branch_name
    )
    return stored is not None and is_supplied_input(
        population, variable, period, stored
    )


def has_owner_site_payment(benunit, period):
    """has_qualifying_site_or_mooring_liability in a home that isn't rented.

    A renter's payment for a site or mooring is part of their rent, so a
    rented home follows the rules for rent whatever the input says."""
    site = benunit("has_qualifying_site_or_mooring_liability", period)
    if not site.any():
        return site
    tenure = benunit.members.household("tenure_type", period)
    return site & ~is_renting_tenure(benunit.value_from_first_person(tenure))


def declared_not_rent_liable(benunit, period):
    """Families supplied as not liable (benunit_is_rent_liable of false).

    In a rented home, the declaration doesn't count for a family with a share
    of the household's rent if another family there is supplied as liable: the
    model doesn't pass that share to the other family, so nobody would get
    support for it."""
    if not _is_supplied(benunit, "benunit_is_rent_liable", period):
        return np.zeros(benunit.count, dtype=bool)
    liable = benunit("benunit_is_rent_liable", period)
    person = benunit.members
    another_liable = benunit.any(person.household.any(benunit.project(liable)))
    has_share = benunit("share_of_household_rent", period) > 0
    renting = is_renting_tenure(
        benunit.value_from_first_person(person.household("tenure_type", period))
    )
    return ~liable & ~(renting & has_share & another_liable)


def _amounts_supplied(benunit, period):
    return _is_supplied(benunit, "benunit_rent", period) or _is_supplied(
        benunit.members, "personal_rent", period
    )


def owes_site_payment(benunit, period):
    """Families that owe a qualifying site or mooring payment for a home that
    isn't rented.

    has_qualifying_site_or_mooring_liability says so, unless the family is
    supplied as not liable. A family that enters no amount of its own gets no
    support, but it is still jointly liable, so its adults are nobody's
    non-dependants (HB reg 3(2)(d), UC Sch 4 para 9(2)(d)). The default amounts
    follow from who owes the payment, so only supplied amounts are read here.
    """
    site = has_owner_site_payment(benunit, period)
    if not site.any():
        return site
    person = benunit.members
    if _is_supplied(benunit, "benunit_is_rent_liable", period):
        site = site & benunit("benunit_is_rent_liable", period)
    # What a boarder or lodger pays the householder isn't a site payment.
    lodging = benunit.sum(add(person, period, LODGING_PAYMENTS)) * ~benunit(
        "benunit_contains_household_head", period
    )
    beyond_lodging = lodging <= 0
    if _amounts_supplied(benunit, period):
        beyond_lodging = beyond_lodging | (benunit("benunit_rent", period) > lodging)
    return site & beyond_lodging


def owner_lodges_with_householder(benunit, period):
    """Families that owe a site or mooring payment and also pay the householder
    as boarders or lodgers. The person they pay, and that person's household,
    are not their non-dependants (HB reg 3(2)(e)(ii)-(iii), UC Sch 4 para
    9(2)(e)), so, like any lodger, they bear no deduction."""
    owes = owes_site_payment(benunit, period)
    if not owes.any():
        return owes
    pays = benunit.any(benunit.members("pays_rent_to_householder", period))
    return owes & pays & ~benunit("benunit_contains_household_head", period)


def reports_site_payment(benunit, period):
    """Families whose supplied amount holds a site or mooring payment. Whatever
    their members don't pay the householder is that payment."""
    owes = owes_site_payment(benunit, period)
    if not owes.any() or not _amounts_supplied(benunit, period):
        return np.zeros_like(owes)
    return owes


def liable_for_rent_or_site(person, period):
    """People liable for the household's rent, or for an owner's site or
    mooring payment (HB reg 12(1)(f)-(g), UC Sch 1 para 2(c)-(d)).

    In a family that owes a site or mooring payment, they are the people
    recorded in is_liable_for_household_rent or, where it records nobody, the
    claimant and partner. That holds whichever family contains the household
    head. Nobody rents an owned home, so its head does not owe another family's
    payment by default: a family without the site fact owes it only where the
    inputs record that it does. A household without a site or mooring payment
    keeps is_liable_for_household_rent.
    """
    liable = person("is_liable_for_household_rent", period)
    benunit = person.simulation.populations["benunit"]
    owes = owes_site_payment(benunit, period)
    if not owes.any():
        return liable
    owes = benunit.project(owes)
    recorded_in_family = benunit.project(benunit.any(liable))
    payers = where(recorded_in_family, liable, person("is_claimant_or_partner", period))
    recorded = is_supplied_input(
        person, "is_liable_for_household_rent", period, liable
    ) | person.household.any(benunit.project(shares_rent_with_head(benunit, period)))
    if _is_supplied(benunit, "benunit_is_rent_liable", period):
        # A family supplied as not liable owes nothing for an owned home.
        recorded = recorded & benunit.project(benunit("benunit_is_rent_liable", period))
    return where(owes, payers, liable & (recorded | ~person.household.any(owes)))
