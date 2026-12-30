from policyengine_uk.model_api import *
from policyengine_uk.utils.contributed_rent import rent_multiplier
from policyengine_uk.utils.uc_social_rent import is_uc_social_rent, claims_fit_bill
from policyengine_uk.variables.household.income.pays_rent_to_householder import (
    household_total_over_families,
)
from policyengine_uk.variables.household.income._householder_rent import (
    rent_after_householder_liability_test,
)


def tenants_from_shares(benunit, period, named, unnamed, shares):
    """Infer whole tenant counts only when the household shares agree."""
    known = named > 0
    people = household_total_over_families(benunit, named, known)
    fraction = household_total_over_families(benunit, shares, known)
    # Pool known families so the result is independent of their order.
    implied = shares * people / where(fraction > 0, fraction, 1)
    count = np.rint(implied)
    adults = benunit.sum(benunit.members("is_claimant_or_partner", period))
    inconsistent = (
        (shares < 0)
        | (abs(implied - count) > 0.001)
        | (known & (count != named))
        | (unnamed & ((count < 1) | (count > adults)))
    )
    total = household_total_over_families(benunit, shares, known | unnamed)
    conflicts = household_total_over_families(benunit, inconsistent, inconsistent)
    valid = (fraction > 0) & (abs(total - 1) <= 0.001) & (conflicts == 0)
    return named + where(unnamed & valid, count, unnamed)


class uc_eligible_rent(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Gross rent meeting the householder liability conditions"
    documentation = (
        "The share owed by the renter, partner and children or qualifying young people they are responsible for, excluding rent "
        "owed to a resident close relative of the claimant, partner, or a "
        "child or qualifying young person they are responsible for (including "
        "a relationship recorded as PARENT), or under a "
        "known noncommercial agreement. For shared social rent in Northern "
        "Ireland, paragraph 34(4) divides the bill by all liable people and "
        "multiplies by the number of listed people. A positive family share "
        "without named tenants counts in proportion to known tenants' shares "
        "when this gives a consistent whole number of eligible adults. "
        "Otherwise it counts as one tenant. A family declining "
        "Universal Credit still counts towards liability but adds no claim "
        "against the bill. If the claims together exceed "
        "the bill, the model uses the liable tenants' shares under paragraph 34(5). "
        "For a £12,000 bill, a couple with one liable partner and a second tenant "
        "claiming separately get £6,000 each instead of £12,000 and £6,000. "
        "A claim cannot cover another adult's "
        "separate lodging bill. UNKNOWN facts retain the existing "
        "assumptions. Gross personal and family expense inputs remain recorded; "
        "supply this variable to override the eligible amount directly."
    )
    reference = (
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/2",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/34",
        "https://www.legislation.gov.uk/nisr/2017/190/made",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/26",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/2/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/1",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/24",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/2/paragraph/5",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        listed = person("is_uc_assessed_claimant", period) | person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        )
        rent = rent_after_householder_liability_test(benunit, period, uc_listed=listed)
        country = benunit.household("country", period)
        ni = country == country.possible_values.NORTHERN_IRELAND
        if not ni.any():
            return rent

        # Paragraph 34(4) counts liable people even outside a claim.
        liable = person("is_liable_for_household_rent", period)
        named = benunit.sum(liable)
        shares = benunit("share_of_household_rent", period)
        unnamed = (
            (named == 0) & (shares > 0) & benunit("benunit_is_rent_liable", period)
        )
        # Keep the hypothetical calculation before the first NI claims
        # in 2017-18 (SR 2017/190). It attributed an unnamed share to
        # each assessed claimant outside the head's family.
        before_rollout = period.start.year < 2017
        if before_rollout:
            unnamed = unnamed & ~benunit("benunit_contains_household_head", period)
            liable = liable | (
                benunit.project(unnamed) & person("is_uc_assessed_claimant", period)
            )
            tenants = benunit.sum(liable)
            listed_payers = benunit.sum(listed & liable)
        else:
            tenants = tenants_from_shares(benunit, period, named, unnamed, shares)
            listed_payers = benunit.sum(listed & liable) + (
                unnamed & benunit.any(person("is_uc_assessed_claimant", period))
            )
        payers = household_total_over_families(benunit, tenants, tenants > 0)
        bill = benunit.household("rent", period) * rent_multiplier(benunit, period)
        tenure = benunit("benunit_tenure_type", period)
        listed_count = benunit.sum(listed)
        shared = (
            ni
            & is_uc_social_rent(benunit, period, tenure)
            & (listed_payers > 0)
            & (payers > listed_payers)
            & (listed_count > listed_payers)
            & (bill > 0)
        )
        if not shared.any():
            return rent

        # Only competing claims can trigger the paragraph 34(5) fallback.
        # Keep the ordinary eligible rent for a family declining UC.
        claiming = tenants > 0
        if not before_rollout:
            claiming = claiming & benunit("claims_universal_credit", period)
        proposed = where(shared, bill * listed_count / max_(1, payers), rent)
        total = household_total_over_families(benunit, proposed, claiming)
        return where(shared & claiming & claims_fit_bill(total, bill), proposed, rent)
