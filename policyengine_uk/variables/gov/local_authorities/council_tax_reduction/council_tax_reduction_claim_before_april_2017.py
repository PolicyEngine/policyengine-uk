from policyengine_uk.model_api import *


class council_tax_reduction_claim_before_april_2017(Variable):
    value_type = bool
    entity = BenUnit
    label = "Council Tax Reduction claim has run since before 6 April 2017"
    documentation = (
        "Set for a continuous claim that began before 6 April 2017. Under "
        "Newham paragraph 26(1)(ba), the two-child limit then applies only "
        "to births from 1 April 2018. Family premium protection is separate."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://www.newham.gov.uk/downloads/file/8575/council-tax-reduction-scheme-202526"
