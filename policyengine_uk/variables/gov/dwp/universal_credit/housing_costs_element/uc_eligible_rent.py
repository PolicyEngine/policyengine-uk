from policyengine_uk.model_api import *
from policyengine_uk.utils.contributed_rent import rent_multiplier
from policyengine_uk.utils.uc_social_rent import is_uc_social_rent
from policyengine_uk.variables.household.income._householder_rent import (
    rent_after_householder_liability_test,
)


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
        "known noncommercial agreement. A joint tenant retains their separate "
        "share of the household rent. Northern Ireland counts all listed people "
        "for shared social rent, up to the whole bill. A claim cannot cover another adult's "
        "separate lodging bill. UNKNOWN facts retain the existing "
        "assumptions. Gross personal and family expense inputs remain recorded; "
        "supply this variable to override the eligible amount directly."
    )
    reference = (
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/2",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/34",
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

        # Mirror the shared bill's liability count, including families with
        # a supplied share but no individually named tenant.
        liable = person("is_liable_for_household_rent", period)
        unnamed = (
            ~benunit.any(liable)
            & ~benunit("benunit_contains_household_head", period)
            & (benunit("share_of_household_rent", period) > 0)
            & benunit("benunit_is_rent_liable", period)
        )
        liable = liable | (
            benunit.project(unnamed) & person("is_uc_assessed_claimant", period)
        )
        payers = benunit.max(person.household.sum(liable))
        listed_payers = benunit.sum(listed & liable)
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
        # NI Sch 4 para 34(4) counts every listed person. Model the
        # discretion in (5) by limiting each claim to the whole bill.
        share = min_(listed_count, payers) / max_(1, payers)
        return where(shared, bill * share, rent)
