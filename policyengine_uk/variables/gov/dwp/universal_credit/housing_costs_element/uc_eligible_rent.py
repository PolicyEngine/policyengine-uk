from policyengine_uk.model_api import *
from policyengine_uk.utils.contributed_rent import rent_multiplier
from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.supplied_inputs import supplied_rows
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction._uc_claims import (
    claim_home,
)
from policyengine_uk.utils.uc_social_rent import is_uc_social_rent, claims_fit_bill
from policyengine_uk.variables.household.income.pays_rent_to_householder import (
    household_total_over_families,
)
from policyengine_uk.variables.household.income._householder_rent import (
    rent_after_householder_liability_test,
)


def tenants_from_shares(benunit, period, social, liable, shares):
    """Return tenant counts and homes requiring the original bill calculation."""
    tenants = benunit.sum(liable)
    fallback = np.zeros(benunit.count, dtype=bool)
    entered = supplied_rows(benunit, "share_of_household_rent", period)
    if not (social & entered).any():
        return tenants, fallback

    named = benunit.sum(
        liable & supplied_rows(benunit.members, "is_liable_for_household_rent", period)
    )
    home = claim_home(benunit, period)
    # A zero alone is not evidence of omission. Use only recorded gaps.
    missing = ~split_amount_rows(benunit, "share_of_household_rent", period, shares)
    remainder = 1 - np.bincount(home, weights=shares)[home]
    sole = missing & (np.bincount(home, weights=missing)[home] == 1)
    shares = where(sole & (remainder > 0), remainder, shares)
    unnamed = social & entered & (shares > 0) & (named == 0)
    if not unnamed.any():
        return tenants, fallback

    # Only homes with an unnamed share need to try candidate totals.
    rows = np.isin(home, home[unnamed])
    _, group = np.unique(home[rows], return_inverse=True)
    adults = benunit.sum(benunit.members("is_claimant_or_partner", period))[rows]
    limits = np.bincount(group, weights=adults)
    share = shares[rows]
    minimum = np.maximum(named[rows], share > 0)
    matches = np.zeros(len(limits), dtype=int)
    result = np.zeros_like(share)
    for total in range(1, int(limits.max()) + 1):
        count = np.rint(share * total)
        # Half a percentage point for two-place rounding, plus float32 storage.
        valid = (
            (share >= 0)
            & (abs(share - count / total) <= 0.0050001)
            & (count >= minimum)
            & (count <= adults)
        )
        fits = (limits >= total) & (np.bincount(group, weights=count) == total)
        fits &= np.bincount(group, weights=~valid) == 0
        matches += fits
        result[fits[group]] = count[fits[group]]
    fallback[rows] = matches[group] != 1
    tenants[rows] = result
    return tenants, fallback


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
        "multiplies by the number of listed people. From model year 2017, "
        "a declining tenant counts towards liability without adding a claim. "
        "For unnamed shares the model tries whole tenant counts consistent "
        "with shares rounded to two decimals, entered liabilities (excluding "
        "defaults) and each family's adults. A single gap takes the remainder "
        "only when the input record distinguishes it from zero. If no unique "
        "total fits, the earlier calculation applies, "
        "counting assessed claimants for unnamed shares outside the head's "
        "family and testing all tenant families against the bill. "
        "If claims exceed the bill, using the liable tenants' shares is "
        "the model's choice under paragraph 34(5), which gives the "
        "Department discretion. "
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
        shares = benunit("share_of_household_rent", period)
        bill = benunit.household("rent", period) * rent_multiplier(benunit, period)
        tenure = benunit("benunit_tenure_type", period)
        social = ni & is_uc_social_rent(benunit, period, tenure)
        if not social.any():
            return rent

        # Before the first NI claims (SR 2017/190), and where shares do
        # not identify one total, retain both parts of the original rule.
        assessed = person("is_uc_assessed_claimant", period)
        if period.start.year < 2017:
            fallback = np.ones(benunit.count, dtype=bool)
            tenants = benunit.sum(liable)
        else:
            tenants, fallback = tenants_from_shares(
                benunit, period, social, liable, shares
            )
        listed_payers = np.minimum(tenants, benunit.sum(listed & liable))
        listed_payers = where(
            (tenants > 0) & ~benunit.any(liable) & benunit.any(assessed),
            1,
            listed_payers,
        )
        payers = household_total_over_families(benunit, tenants, tenants > 0)
        if fallback.any():
            unnamed = (
                ~benunit.any(liable)
                & ~benunit("benunit_contains_household_head", period)
                & (shares > 0)
                & benunit("benunit_is_rent_liable", period)
            )
            original = liable | (benunit.project(unnamed) & assessed)
            tenants = where(fallback, benunit.sum(original), tenants)
            payers = where(
                fallback, benunit.max(person.household.sum(original)), payers
            )
            listed_payers = where(
                fallback, benunit.sum(listed & original), listed_payers
            )
        listed_count = benunit.sum(listed)
        shared = (
            social
            & (listed_payers > 0)
            & (payers > listed_payers)
            & (listed_count > listed_payers)
            & (bill > 0)
        )
        if not shared.any():
            return rent

        # Where the number of tenants is known, only families that claim count
        # towards the bill. Elsewhere every tenant family does, as before.
        claiming = tenants > 0
        if not fallback.all():
            claiming &= fallback | benunit("claims_universal_credit", period)
        proposed = where(shared, bill * listed_count / max_(1, payers), rent)
        total = household_total_over_families(benunit, proposed, claiming)
        return where(shared & claiming & claims_fit_bill(total, bill), proposed, rent)
