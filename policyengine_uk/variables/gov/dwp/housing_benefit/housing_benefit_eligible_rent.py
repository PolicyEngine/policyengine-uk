from policyengine_uk.model_api import *
from policyengine_uk.utils.contributed_rent import rent_multiplier
from policyengine_uk.utils.single_precision import exact_pence
from policyengine_uk.variables.household.consumption.rent._site_payment import (
    liable_for_rent_or_site,
)
from policyengine_uk.variables.household.income._householder_rent import (
    claim_share_of_direct_rent,
    hb_excluded_householder_rent,
    rent_after_householder_liability_test,
)


def eligible_rent_pence(benunit, period):
    """housing_benefit_eligible_rent in pence, in 64 bits.

    A joint tenant's share of a whole-penny rent can be a fraction of a penny,
    which 32-bit storage moves. Work it out again from the household's rent,
    the people liable for it and what members pay the householder. A rent
    supplied or reformed at any step differs from that and stays as stored."""
    person = benunit.members
    liable = liable_for_rent_or_site(person, period)
    liable_people = benunit.max(person.household.sum(liable))
    claimant = person("is_claimant_or_partner", period)
    claim = claim_share_of_direct_rent(benunit, period)
    share = claim * benunit.sum(liable) / max_(liable_people, 1)
    paid_to_householder = sum(
        exact_pence(person(payment, period))
        for payment in ["rent_paid_as_boarder", "rent_paid_as_lodger"]
    )
    worked_out = exact_pence(benunit.household("rent", period)) * share + benunit.sum(
        paid_to_householder * claimant * ~hb_excluded_householder_rent(person, period)
    )
    return exact_pence(
        benunit("housing_benefit_eligible_rent", period),
        worked_out * rent_multiplier(benunit, period),
    )


class housing_benefit_eligible_rent(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Gross rent meeting the householder liability conditions"
    documentation = (
        "The claimant and partner’s share of rent before caps and charges, excluding rent "
        "owed to a resident close relative, the parent of a child the claimant "
        "or partner is responsible for, or under a known noncommercial "
        "agreement. A joint tenant retains their separate share of the household "
        "rent, excluding the separate lodging bill of a known commercial payer "
        "in their unit regardless of where the payer normally resides. "
        "UNKNOWN facts retain the existing "
        "assumptions. Gross personal and family expense inputs remain recorded; "
        "supply this variable to override the eligible amount directly."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/9",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/9",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/9",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/8",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/9",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12B",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/20",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/137",
    )

    def formula(benunit, period, parameters):
        return rent_after_householder_liability_test(benunit, period)
