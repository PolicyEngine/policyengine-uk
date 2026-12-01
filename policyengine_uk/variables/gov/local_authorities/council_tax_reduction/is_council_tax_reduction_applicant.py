from policyengine_uk.model_api import *


class is_council_tax_reduction_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Named Council Tax Reduction applicant"
    documentation = (
        "Supply true for the one liable person named on the application. "
        "The Scottish working-age earnings disregard uses this person's "
        "Universal Credit capability assessment. With no single liable "
        "applicant named, it tests either liable partner's assessment."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/11",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/3/paragraph/4",
    )
