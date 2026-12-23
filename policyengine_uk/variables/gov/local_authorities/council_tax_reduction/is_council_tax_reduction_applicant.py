from policyengine_uk.model_api import *


class is_council_tax_reduction_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Named Council Tax Reduction applicant"
    documentation = (
        "Supply true for the one liable person named on the application. "
        "The Scottish working-age earnings disregard based on Universal "
        "Credit requires this person to hold the award. It checks for an "
        "element in the award under the April 2022 rules and a capability "
        "assessment from 20 June 2022. With no single liable applicant named, "
        "the model estimates the couple's disregard using either liable partner."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/11",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/3/paragraph/4",
    )
