from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


class is_child_or_young_person_for_council_tax_reduction(Variable):
    """Child or young person in the applicant's family for Council Tax Reduction.

    Every scheme defines a child as a person under 16. They differ on the
    young person:

    - Scotland's working-age scheme, from 1 April 2022, uses the Universal
      Credit child and the qualifying young person of UC Regs 2013 reg. 5
      (Council Tax Reduction (Scotland) Regulations 2021 reg. 6(1)). The
      Secretary of State has reg. 5(5) apply as if it also named an existing
      benefit, for a person entitled to one (SI 2014/1230 reg. 28(b)). Under
      Interpretation Act 1978 s. 20(2), which s. 23(1) applies to subordinate
      legislation, the model reads the Scottish Ministers' reference to reg. 5
      as including that modification. So a person who is entitled to and
      receives Income Support, Housing Benefit, a tax credit, income-related
      ESA or income-based JSA is not a young person here, and the formula
      reads is_child_or_qualifying_young_person_for_universal_credit, which
      applies is_qualifying_young_person_for_universal_credit. The law is
      unsettled on whether the Scottish reference carries reg. 28(b). The
      applicant is responsible for a child or young person who normally lives
      with them, never for one they live with as a couple, and no one is
      responsible for one placed with a foster carer (reg. 7).
    - England, Wales and Scotland's pension-age scheme use the Child Benefit
      qualifying young person (SI 2012/2885 reg. 2; WSI 2013/3029 reg. 2; SSI
      2012/319 reg. 4), as Housing Benefit does.

    The scheme follows the family's own pensioner status
    (council_tax_reduction_pensioner).

    Scottish working-age claims from April 2022 apply the Scottish placement
    test to children normally living with the applicant. Welsh working-age
    claims can reflect an authority's decision to include a visiting
    looked-after child. The other Child Benefit routes use the legacy
    family flag, including its exclusions for looked-after and adopted children.
    Before 1 April 2022 Scotland's working-age scheme follows the Child
    Benefit branch.
    """

    value_type = bool
    entity = Person
    label = "Child or young person for Council Tax Reduction"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/4",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/5",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/28",
        "https://www.legislation.gov.uk/ukpga/1978/30/section/20",
        "https://www.legislation.gov.uk/ukpga/1978/30/section/23",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/6",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/7",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/4",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/2",
        "https://www.legislation.gov.uk/wsi/2013/3029/regulation/2",
    )

    def formula(person, period, parameters):
        p = parameters(
            period.start.offset(3, "month")
        ).gov.local_authorities.scotland.council_tax_reduction.working_age
        country = person.household("country", period)
        working_age = ~person.benunit("council_tax_reduction_pensioner", period)
        scottish_working_age = (
            (country == Country.SCOTLAND)
            & working_age
            & p.young_person_follows_universal_credit
        )
        claimant_or_partner = person("is_claimant_or_partner", period)
        looked_after = person("is_looked_after_child", period)
        placement = person(
            "council_tax_reduction_working_age_scottish_child_placement", period
        )
        # Regulation 7 counts the specified family or kinship placements
        # from April 2022. The 2024 amendment excludes only foster placements.
        eligible_placement = (
            placement == placement.possible_values.PARENT_OR_KINSHIP
        ) | (
            p.excludes_only_foster_placements
            & (placement == placement.possible_values.OTHER)
        )
        uc_child = person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        )
        age_qualified = person("is_child_for_universal_credit", period) | person(
            "is_qualifying_young_person_for_universal_credit", period
        )
        scottish_child = (
            where(looked_after, eligible_placement & age_qualified, uc_child)
            & ~claimant_or_partner
            & (placement != placement.possible_values.FOSTER)
        )
        child_benefit = person("is_child_or_young_person_for_legacy_benefits", period)
        welsh_visiting_child = (
            (country == Country.WALES)
            & working_age
            & looked_after
            & ~claimant_or_partner
            & person(
                "council_tax_reduction_working_age_welsh_looked_after_child_in_family",
                period,
            )
        )
        return where(
            scottish_working_age, scottish_child, child_benefit | welsh_visiting_child
        )
