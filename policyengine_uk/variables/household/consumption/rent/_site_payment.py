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


def _amounts_supplied(benunit, period):
    return _is_supplied(benunit, "benunit_rent", period) or _is_supplied(
        benunit.members, "personal_rent", period
    )


def owes_site_payment(benunit, period):
    """Families that owe a qualifying site or mooring payment.

    has_qualifying_site_or_mooring_liability says so, unless the family is
    supplied as not liable. A family that enters no amount of its own gets no
    support, but it is still jointly liable, so its adults are nobody's
    non-dependants (HB reg 3(2)(d), UC Sch 4 para 9(2)(d)). The default amounts
    follow from who owes the payment, so only supplied amounts are read here.
    """
    site = benunit("has_qualifying_site_or_mooring_liability", period)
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
    others = (
        recorded
        | is_renting_tenure(person.household("tenure_type", period))
        | ~person.household.any(owes)
    )
    return where(owes, payers, liable & others)
