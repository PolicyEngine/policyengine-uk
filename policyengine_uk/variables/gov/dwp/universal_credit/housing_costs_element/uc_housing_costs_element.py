from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.household.consumption.rent._site_payment import (
    declared_not_rent_liable,
    has_owner_site_payment,
)
from policyengine_uk.variables.household.income._householder_rent import (
    only_landlord_rent_remains,
    uc_disallowed_householder_rent,
)


class uc_housing_costs_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit housing costs element"
    documentation = (
        "The rent first meets the supplied resident-householder relationship and "
        "commercial-agreement liability tests (uc_eligible_rent); gross expenses "
        "remain recorded even where support is barred. "
        "The Universal Credit housing costs element for a renter: eligible "
        "rent, limited for a private renter by the Local Housing Allowance "
        "(uc_LHA_cap), less non-dependant deductions. A joint tenant's share "
        "counts even if they pay nothing towards the rent. A supplied "
        "benunit_is_rent_liable of false makes the element nil, unless "
        "is_liable_for_household_rent is also supplied as true for a claimant, "
        "their partner or a child or qualifying young person they are "
        "responsible for in a rented home, or another family in the rented "
        "home is supplied as liable and this one has a share of its rent. An owner with qualifying site or "
        "mooring payment liability "
        "(has_qualifying_site_or_mooring_liability) uses "
        "the existing social rent route when the independently supplied "
        "qualifying_site_or_mooring_provider_is_social is true; otherwise "
        "the private capped-rent route applies. The existing council or "
        "housing association tenure proxy retains priority. The provider "
        "fact alone does not open the qualifying-payment route or establish "
        "overall benefit eligibility, and it does not change tenure or "
        "allocate mixed private and social payments. "
        "The Secretary of State "
        "excludes payments for specified or temporary accommodation from "
        "rent payments (UC Regs 2013 Sch 1 paras 3(h), 3(i), 3A and 3B; NI: "
        "SR 2016/216 Sch 1 paras 3(e), 3(ea), 4 and 4A), so the element is "
        "nil for a family with in_specified_or_temporary_accommodation; "
        "Housing Benefit pays that rent instead (housing_benefit_eligible). "
        "The element is also nil for a family that would not claim it "
        "(would_claim_uc_housing_costs_element, true by default)."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "would_claim_uc_housing_costs_element"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/2/paragraph/1",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/2/paragraph/5",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/26",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/2/paragraph/1",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/2/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/3A",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/3B",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/1/paragraph/4",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/1/paragraph/4A",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/26",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/30",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/33",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/34",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/2",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/29",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/32",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/33",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/20",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/22",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/25",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/19",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/21",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/24",
    )

    def formula(benunit, period, parameters):
        # The family's own tenure: a boarder or lodger is a private renter
        # whatever the household's tenure (UC Regs 2013 Sch 4 para 20).
        tenure_type = benunit("benunit_tenure_type", period)
        tenure_types = tenure_type.possible_values
        site_or_mooring = has_owner_site_payment(benunit, period)
        social_provider = benunit(
            "qualifying_site_or_mooring_provider_is_social", period
        )
        # UC Sch 2 para 5 can also bar lodging because of a child's
        # relationship to a non-parent. Only the joint tenancy remains for UC,
        # even if HB still recognises the private agreement.
        landlord_only = only_landlord_rent_remains(
            benunit, period, uc_disallowed_householder_rent(benunit.members, period)
        )
        household_tenure = benunit.household("tenure_type", period)
        social = (tenure_types.RENT_FROM_COUNCIL, tenure_types.RENT_FROM_HA)
        social_rent = where(
            landlord_only, is_in(household_tenure, *social), is_in(tenure_type, *social)
        )
        rent = benunit("uc_eligible_rent", period)
        # Universal Credit has its own monthly national maximum, which is
        # set independently of the weekly Housing Benefit one.
        rent_cap = benunit("uc_LHA_cap", period)
        capped_rent_amount = min_(rent_cap, rent)
        # Qualifying site and mooring payments are rent payments even where
        # the family owns its home (Sch 1 para 2(c)-(d); NI: the same).
        # Their provider is established separately under Sch 4 para 2:
        # social payments use Part 5 (GB para 30; NI para 29), while private
        # payments keep the LHA cap (GB paras 20, 22, 25; NI 19, 21, 24).
        # Keep the existing social-tenure proxy first; the provider fact
        # alone cannot admit an otherwise non-qualifying owner payment.
        max_housing_costs = select(
            [
                social_rent | (site_or_mooring & social_provider),
                (tenure_type == tenure_types.RENT_PRIVATELY) | site_or_mooring,
            ],
            [rent, capped_rent_amount],
            default=0,
        )
        non_dependent_deductions = benunit("uc_non_dep_deductions", period)
        # Payments for specified or temporary accommodation aren't rent
        # payments (Sch 1 para 3(h) and (i); NI: SR 2016/216 Sch 1 para 3(e)
        # and (ea)), so they bring no housing costs element.
        excluded = benunit("in_specified_or_temporary_accommodation", period)
        # By default benunit_is_rent_liable only says whether the family has a
        # rent amount. A joint tenant who pays nothing has none, but still
        # owes a share of the bill (Sch 4 paras 24(4) and 35(4)), which
        # uc_eligible_rent includes. So only a supplied false denies the
        # element (reg 25).
        declared_not_liable = declared_not_rent_liable(benunit, period)
        # A supplied tenancy still counts in a rented home, as in
        # housing_benefit_eligible. For Universal Credit, the claimant is also
        # treated as liable where their child or qualifying young person is
        # (Sch 2 para 1(1)(a); NI: the same).
        person = benunit.members
        personal_liability = person("is_liable_for_household_rent", period)
        personal_declared = is_supplied_input(
            person, "is_liable_for_household_rent", period, personal_liability
        )
        listed = person("is_uc_assessed_claimant", period) | person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        )
        renting = social_rent | (tenure_type == tenure_types.RENT_PRIVATELY)
        personal_tenancy = (
            renting & personal_declared & benunit.any(listed & personal_liability)
        )
        denied = declared_not_liable & ~personal_tenancy
        element = max_(max_housing_costs - non_dependent_deductions, 0)
        return where(excluded | denied, 0, element)
