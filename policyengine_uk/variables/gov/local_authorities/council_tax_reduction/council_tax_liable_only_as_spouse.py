from policyengine_uk.model_api import *


class council_tax_liable_only_as_spouse(Variable):
    value_type = bool
    default_value = False
    entity = Person
    label = "Liable for council tax only as a spouse or civil partner"
    documentation = (
        "Set this to true for a person liable for council tax solely as the "
        "spouse or civil partner of a liable person under section 9 of the "
        "Local Government Finance Act 1992, or sections 77 and 77A in Scotland. "
        "They share liability for the bill. Schemes that exclude this form of "
        "liability leave them out when dividing a non-dependant deduction. "
        "By default the model treats each liable person as independently liable, "
        "unless council_tax_resident_interest says that they have no interest in "
        "the home and their partner has one."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/14/section/9",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/77",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/77A",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/90",
    )
