from policyengine_uk.model_api import *


class is_child_benefit_claimant(Variable):
    value_type = bool
    entity = Person
    label = "Child Benefit claimant for the tax year"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2003/1/section/681B"
    documentation = (
        "Identifies the sole claimant when supplying an annual benefit-unit "
        "Child Benefit total. Supply is_claimant_or_partner when the "
        "benefit-unit relationship needs to be explicit. Supply weekly "
        "amounts and partner IDs if the claimant or partnership changes."
    )
