from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments
from policyengine_uk.utils.uc_award_periods import (
    averaged_over_the_year,
    beside_a_carer,
)


class tv_licence_free_licence_share(Variable):
    label = "Share of the year covered by a free TV licence"
    documentation = (
        "Share of the year for which the household qualifies for the complete "
        "age-based TV licence exemption. Where Pension Credit is required, "
        "the qualifying older person must belong to the recipient's benefit "
        "unit. A resident of accommodation covered by the residential care "
        "licence (lives_in_tv_licence_residential_care_accommodation) "
        "qualifies on age alone. This excludes the blind discount."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/21/section/365A",
        "https://www.legislation.gov.uk/uksi/2022/693/pdfs/uksi_20220693_en.pdf",
        "https://www.gov.uk/government/news/bbc-and-governments-joint-statement-on-delaying-the-tv-licence-fee-for-over-75s",
        "https://www.gov.uk/free-discount-tv-licence",
        "https://www.gov.uk/government/publications/pension-credit-technical-guidance/a-detailed-guide-to-pension-credit-for-advisers-and-others",
        "https://www.nidirect.gov.uk/articles/free-tv-licences",
        "https://www.legislation.gov.uk/uksi/2004/692/regulation/5",
        "https://www.legislation.gov.uk/uksi/2004/692/regulation/6",
        "https://assets.publishing.service.gov.uk/media/6a578e479e63154454413739/Licence_Fee_Trust_Statement_Accessible.pdf",
    )

    def formula(household, period, parameters):
        person = household.members
        receives_pc = person.benunit("pension_credit", period) > 0
        # The BBC gives residents aged 75 or over in qualifying residential
        # care accommodation a free licence without Pension Credit, as
        # SI 2004/692 reg 6(3) did before August 2020.
        in_residential_care = household(
            "lives_in_tv_licence_residential_care_accommodation", period
        )
        free_licence_share = 0
        for aged_rules, share in fiscal_year_segments(
            parameters.gov.dcms.bbc.tv_licence.discount.aged,
            period.start.year,
        ):
            aged = person("age", period) >= aged_rules.min_age
            has_aged = household.any(aged)
            has_aged_with_pc = household.any(aged & receives_pc)
            meets_pc_requirement = (
                not_(aged_rules.must_claim_pc) | has_aged_with_pc | in_residential_care
            )
            free_licence_share += (
                has_aged * meets_pc_requirement * aged_rules.discount * share
            )
        # A carer's Universal Credit for some months of 2021-22 opens or ends
        # Pension Credit in those months only.
        return averaged_over_the_year(
            household,
            period,
            parameters,
            "tv_licence_free_licence_share",
            free_licence_share,
            concerns=lambda: beside_a_carer(household, period, free_licence_share),
        )
