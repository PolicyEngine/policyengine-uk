from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.legacy_benefits_home_letting_income import (
    home_letting_income,
    pays_disregarded_rent_to_head,
)


class council_tax_reduction_home_letting_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Rent from letting part of the home counted for Council Tax Reduction"
    documentation = (
        "Working-age payments newly classified as non-dependant payments by supplied "
        "householder facts are disregarded (English Default Scheme Appendix 8 "
        "paragraph 25; Welsh Schedule 9 paragraph 25). Pension-age receipts retain "
        "their existing treatment. "
        "Rent the Council Tax Reduction applicant and any partner "
        "(is_council_tax_reduction_applicant_or_partner) receive for letting "
        "part of the home they live in, after the weekly disregards: rent "
        "from a sub-tenant outside the household (sublet_income), less the "
        "sub-tenant disregard for one occupier, and, where the household "
        "head is the applicant or partner, rent from boarders and lodgers in "
        "the household, less the board and lodging disregard for each "
        "boarder and the lodger disregard. Where the household head applies "
        "alone, the head is the applicant, so the head's own rent counts and "
        "the benefit unit's claimant's and partner's does not. The "
        "pension-age disregards apply where the applicant falls under the "
        "pension-age scheme (council_tax_reduction_pensioner): there the "
        "lodger disregard applies per person, and under the working-age "
        "scheme per lodger family. "
        "council_tax_reduction_applicable_income decides on which routes it "
        "counts."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/2012/2886/appendix/8/paragraph/25",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/25",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/2",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/11",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/16",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/5/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/5/paragraph/10",
    ]

    def formula(benunit, period, parameters):
        applicant_or_partner = benunit.members(
            "is_council_tax_reduction_applicant_or_partner", period
        )
        pensioner = benunit("council_tax_reduction_pensioner", period)
        before = home_letting_income(
            benunit, period, parameters, applicant_or_partner, pensioner
        )
        after = home_letting_income(
            benunit,
            period,
            parameters,
            applicant_or_partner,
            pensioner,
            disregard_non_dependants=pays_disregarded_rent_to_head(benunit, period),
        )
        return where(pensioner, before, after)
