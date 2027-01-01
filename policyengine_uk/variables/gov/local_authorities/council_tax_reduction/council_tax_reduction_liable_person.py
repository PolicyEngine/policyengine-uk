from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    is_independent_ctr_joint_tenant,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_newham_area,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_joint_liability_share import (
    confirmed_full_time_student,
)
from policyengine_uk.variables.household.consumption.rent.liable_for_share_of_household_rent import (
    shares_rent_with_head,
)


class council_tax_reduction_liable_person(Variable):
    value_type = bool
    entity = Person
    label = "Treated as liable for the council tax in Council Tax Reduction"
    documentation = (
        "Whether the model treats this person as liable to pay the household's "
        "council tax. Enter who would be liable if the home weren't exempt: a "
        "home where every adult is entered as not liable can lose the exemption "
        "for severe mental impairment. In Scotland, answering no for every "
        "adult can also stop the 2022 Cost of Living Award and the 2026 "
        "Household Energy Payment by band. For the 2022 award, answer for "
        "2021-22 as well, the year of the day that counts. Enter the facts "
        "supporting "
        "any exemption too (is_relevant_person_for_council_tax_exemption), "
        "and in_specified_or_temporary_accommodation for a family in a refuge "
        "or temporary accommodation. Liability goes to the resident with the greatest "
        "interest in the dwelling, jointly where several hold the same "
        "interest, and to that person's resident spouse, civil partner or "
        "cohabiting partner. Only residents aged 18 or over count. The model "
        "counts the household head and, when the head is their benefit unit's "
        "claimant or partner, the head's partner. It counts the claimant and "
        "partner of another unit if liable_for_share_of_household_rent is "
        "set on that unit. An adult who is neither claimant nor partner "
        "counts as an independent joint tenant if explicitly marked as "
        "liable for household rent. In England, complete verified "
        "council_tax_resident_interest facts replace that inference. The "
        "first applicable resident class is reduced by the fully qualified "
        "council_tax_liability_disregard_category only for a known mixed "
        "primary group. All-disregarded primary groups retain liability. "
        "Section 9 adds otherwise-nonliable resident partners except those "
        "with a qualified disregard. Unknown interests preserve the legacy "
        "inference. In shared Newham homes with incomplete interests, "
        "the model applies section 6(4) to inferred tenants, without those "
        "whose entered interest ranks below another resident's. Where the "
        "category is unknown it uses enrolment with confirmed full-time "
        "study as a proxy for the student disregard. "
        "Other countries and explicit final-liability inputs retain their "
        "existing treatment. "
        "From 1 April 2026, the Welsh partner exception in section 9(2A)(b) "
        "refers to section 6(4C)'s Welsh disregard test; that separate test is "
        "outside this England-only implementation."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/14/section/6",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/9",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/75",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/77",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/77A",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/99",
    )

    def formula(person, period, parameters):
        adult = person("age", period) >= 18  # s.6(5), s.99(1)
        head = person("is_resolved_household_head", period)
        claimant_or_partner = person("is_claimant_or_partner", period)
        head_is_claimant_or_partner = person.benunit.any(head & claimant_or_partner)
        head_family = person.benunit.any(head)
        heads_partner = head_family & head_is_claimant_or_partner & claimant_or_partner
        sharer = shares_rent_with_head(person.benunit, period)
        legacy = (
            adult & (head | heads_partner | (sharer & claimant_or_partner))
        ) | is_independent_ctr_joint_tenant(person, period)
        # Explicit interests identify the first applicable s6(2)(a)-(e)
        # resident class; household tenure does not identify each owner.
        country = person.household("country", period)
        interest = person("council_tax_resident_interest", period)
        interests = interest.possible_values
        complete_interests = (
            person.household.sum(adult & (interest == interests.UNKNOWN)) == 0
        ) & (person.household.sum(adult) > 0)
        use_verified_facts = (
            country == country.possible_values.ENGLAND
        ) & complete_interests
        rank = np.select(
            [
                interest == interests.FREEHOLDER,
                interest == interests.NON_INFERIOR_LEASEHOLDER,
                interest == interests.STATUTORY_SECURE_OR_INTRODUCTORY_TENANT,
                interest == interests.CONTRACTUAL_LICENSEE,
                interest == interests.RESIDENT_ONLY,
            ],
            [1, 2, 3, 4, 5],
            default=99,
        )
        first_rank = person.household.min(where(adult, rank, 99))
        primary = adult & (rank == first_rank)
        category = person("council_tax_liability_disregard_category", period)
        categories = category.possible_values
        disregarded = (category == categories.SEVERELY_MENTALLY_IMPAIRED) | (
            category == categories.STUDENTS_ETC
        )
        primary_categories_known = (
            person.household.sum(primary & (category == categories.UNKNOWN)) == 0
        )
        # S6(4) applies only to a mixed group. If every primary member is
        # disregarded, s6(3) continues to make them jointly liable.
        mixed_primary = (
            primary_categories_known
            & person.household.any(primary & disregarded)
            & person.household.any(primary & (category == categories.NOT_DISREGARDED))
        )
        retained_primary = primary & ~(mixed_primary & disregarded)
        # S9 adds a resident partner only where otherwise not liable. Its
        # p2/p4 exception must not re-add a removed qualified partner, nor
        # remove a person who retains their own primary liability.
        partner_of_primary = person.benunit.any(retained_primary & claimant_or_partner)
        added_partner = (
            adult & claimant_or_partner & ~primary & partner_of_primary & ~disregarded
        )
        # In Newham apply s 6(4) before either scheme divides a shared
        # bill. A couple alone and an entirely disregarded group keep
        # their existing liability. Verified interests take precedence.
        newham = is_newham_area(person.household("local_authority", period), country)
        shared = person.household.any(legacy & ~head_family)
        inferred = newham & ~use_verified_facts & shared
        if inferred.any():
            # S 6(2): somebody whose entered interest ranks below another
            # resident's isn't liable, except as a liable person's partner.
            outranked = (rank < 99) & (rank > first_rank)
            partner_is_liable = person.benunit.any(claimant_or_partner & ~outranked)
            kept = claimant_or_partner & partner_is_liable
            legacy = legacy & ~(inferred & outranked & ~kept)
            student = confirmed_full_time_student(person, period)
            ignore = disregarded | ((category == categories.UNKNOWN) & student)
            ordinary = person.household.any(legacy & ~ignore)
            legacy = legacy & ~(inferred & ordinary & ignore)
        return where(use_verified_facts, retained_primary | added_partner, legacy)
