from policyengine_uk.model_api import *


class claims_special_tax_site_employer_ni_relief(Variable):
    value_type = bool
    default_value = False
    entity = Person
    definition_period = YEAR
    label = "Employer claims NI relief for Freeport or Investment Zone employees"
    documentation = (
        "Answer yes if the employer or separate secondary contributor claims "
        "relief on this year's pay in a genuine new job in Great Britain. The "
        "employer must not be a public authority. The job began from "
        "6 April 2022 through 30 September 2031 for English Freeports or "
        "30 September 2034 for other sites, with no employment by the "
        "employer or a connected person in the preceding two years. Pay must "
        "be within the first three years and in qualifying weeks. At the "
        "start and after substantial changes the employer must reasonably "
        "expect at least 60% of working time at one designated Freeport or "
        "Investment Zone site where it has premises. If the secondary contributor "
        "differs from the employer, use the contributor's expectation and business "
        "premises instead. The two-year exclusion also covers employment by the "
        "contributor or anyone connected with it. Stop when the working-time test ceases "
        "to hold. Allow qualifying disability, pregnancy or maternity "
        "adjustments. Check site designation and dates before claiming."
    )
    reference = [
        "https://www.legislation.gov.uk/ukpga/2022/9/section/1",
        "https://www.legislation.gov.uk/ukpga/2022/9/section/2",
        "https://www.gov.uk/guidance/check-if-you-can-claim-national-insurance-relief-in-uk-freeport-or-investment-zone-special-tax-sites",
    ]

    def formula(person, period, parameters):
        # An election for another year must not carry over.
        return person.filled_array(False)
