"""Social sector size criteria, before non-dependant deductions."""

import numpy as np

from policyengine_uk.utils.single_precision import exact_pence
from policyengine_uk.utils.tenure import owes_site_payment
from policyengine_uk.variables.gov.dwp.LHA_allowed_bedrooms import child_bedrooms
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    lives_elsewhere,
)
from policyengine_uk.variables.gov.dwp.housing_benefit_LHA_allowed_bedrooms import (
    occupies_dwelling_in_own_claim,
)
from policyengine_uk.variables.household.income.pays_rent_to_householder import (
    household_total_over_families,
)


def social_hb_bedrooms(benunit, period, parameters, tenants):
    """B13(5)-(9) counts the whole dwelling before apportionment.

    Adding private entitlements would omit cross-family child sharing and
    count shared non-dependants more than once.
    """
    person = benunit.members

    placed = person("is_placed_child_or_young_person_for_housing_benefit", period)

    # B13(5) counts those who occupy the dwelling as their home. A patient does
    # so for up to 52 weeks of absence (reg 7(17)). After that another family's
    # claim leaves them out, whoever they are.
    away = lives_elsewhere(person, period)
    in_own_claim = occupies_dwelling_in_own_claim(person, period)

    def total(values):
        here = values & ~away
        others = benunit.max(person.household.sum(here)) - benunit.sum(here)
        return others + benunit.sum(values & in_own_claim)

    age = person("age", period)
    partner = person("is_claimant_or_partner", period)
    couple = partner & person.benunit("is_couple", period)
    separate = person.benunit.any(
        person("is_member_of_couple_who_cannot_share_bedroom", period)
    )

    def occupants(group):
        # Reg 21(3) excludes placements with this claimant or partner only.
        return total(group) - benunit.sum(group & placed & in_own_claim)

    # A couple shares a room in another family's claim only while both live here.
    sharing_couple = couple & ~separate
    split = person.benunit.any(partner & away)
    couples = (total(sharing_couple & ~split) + benunit.sum(sharing_couple & split)) / 2
    adults = occupants(age >= 16) - couples
    child = age < 16
    own = person("is_child_who_cannot_share_bedroom", period)
    sharing = child & ~own
    young = age < 10
    male = person("is_male", period)
    children = occupants(child & own) + child_bedrooms(
        occupants(sharing & young & male),
        occupants(sharing & ~young & male),
        occupants(sharing & young & ~male),
        occupants(sharing & ~young & ~male),
    )
    carers = household_total_over_families(
        benunit,
        benunit("is_housing_benefit_qualifying_parent_or_carer", period),
        tenants,
    )
    care = person("meets_lha_overnight_care_condition", period)
    liable_partner = partner & benunit.project(tenants)
    other_tenant = ~partner & person("is_liable_for_household_rent", period)
    # A qualifying claimant and partner share one overnight care room.
    tenant_care = benunit.any(care & liable_partner)
    care_here = benunit.any(care & liable_partner & ~away)
    care_rooms = household_total_over_families(benunit, care_here, tenants) + (
        tenant_care & ~care_here
    )
    if parameters(period).gov.dwp.LHA.overnight_care_beyond_claimant:
        # From April 2017, one room per group under B13(6)(a) and (ab).
        other_care = (care_rooms > tenant_care) | (total(care & other_tenant) > 0)
        family_care = tenant_care | (total(care & ~liable_partner & ~other_tenant) > 0)
        care_rooms = other_care.astype(int) + family_care
    else:
        # Earlier B13(7)(b) and (9)(c) count each additional qualifying
        # adult joint tenant, even in the claimant’s own benefit unit.
        care_rooms = care_rooms + total(care & other_tenant & (age >= 16))
    return adults + children + carers + care_rooms


def rent_after_size_criteria(benunit, period, parameters, rent, social, *, uc):
    """Return UC rent in pounds or HB rent in pence, in the caller's units."""
    rooms = benunit.household("num_bedrooms", period)
    affected = social & (rent > 0)
    if uc:
        affected &= rooms > 0
    else:
        protected = exact_pence(
            benunit("housing_benefit_protected_social_rent", period)
        )
        affected &= (rooms > 0) | (protected > rent)
    if not affected.any():
        return rent

    p = parameters(period).gov.dwp.social_rent
    country = benunit.household("country", period)
    ni = country == country.possible_values.NORTHERN_IRELAND
    # Include the effect of Northern Ireland compensation in both awards,
    # except for an owner's site or mooring payment (NI UC Regs Sch 4 para 35).
    affected &= ~ni | (uc & owes_site_payment(benunit, period))
    affected &= ~benunit("is_shared_ownership_tenancy", period)
    if p.sanctuary_exemption:
        affected &= ~benunit("meets_sanctuary_scheme_exemption", period)

    person = benunit.members
    liable = person("is_liable_for_household_rent", period)
    tenants = benunit.any(liable) | (benunit("share_of_household_rent", period) > 0)
    joint = household_total_over_families(benunit, 1, tenants) > 1
    # Separate rent bills do not tell us how many rooms each family rents.
    # Keep explicit joint tenancies on the whole-dwelling rules.
    paying = social & (benunit("benunit_rent", period) > 0)
    separate_bills = household_total_over_families(benunit, 1, paying) > 1
    affected &= joint | ~separate_bills
    if uc:
        # Sch 4 para 35(4) apportions the full bill when someone outside
        # the listed persons is liable. Only 34 and 35(3) invoke 36.
        listed = person("is_claimant_or_partner", period) | person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        )
        affected &= p.uc_in_force
        affected &= ~joint & ~benunit.any(liable & ~listed)
        allowed = benunit("LHA_allowed_bedrooms", period)
    else:
        # A13(2)(d) applies even on a working-age mixed-age claim.
        pension_age = person("has_attained_state_pension_credit_qualifying_age", period)
        mobile = benunit.household("accommodation_type", period)
        affected &= ~benunit.any(person("is_claimant_or_partner", period) & pension_age)
        affected &= mobile != mobile.possible_values.MOBILE
        affected &= ~benunit("in_specified_or_temporary_accommodation", period)
        allowed = social_hb_bedrooms(benunit, period, parameters, tenants)

    # Apply the same percentage to each HB rent share without intermediate
    # rounding. Neither benefit uses the private four-bedroom ceiling here.
    spare = rooms - allowed
    rate = np.where(spare == 1, p.one_spare, p.two_or_more_spare)
    reduced = np.where(spare > 0, rent * (1 - rate), rent)
    if not uc:
        reduced = np.maximum(reduced, protected)
    # Keep the original precision for the subsequent UC contribution,
    # including in batches containing unreported and private rents.
    return np.where(affected, reduced, rent).astype(rent.dtype, copy=False)
