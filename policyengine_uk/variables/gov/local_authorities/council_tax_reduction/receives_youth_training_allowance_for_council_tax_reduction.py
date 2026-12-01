from policyengine_uk.model_api import *


class receives_youth_training_allowance_for_council_tax_reduction(Variable):
    value_type = bool
    entity = Person
    label = "Receives a qualifying Council Tax Reduction youth training allowance"
    documentation = (
        "Whether this person receives a training allowance under a youth "
        "training scheme qualifying for the local Council Tax Reduction "
        "non-dependant exemption."
    )
    definition_period = YEAR
    set_input = set_input_dispatch_by_period
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/30/made",
        "https://www.kingston.gov.uk/sites/default/files/2026-07/Council%20Tax%20Reduction%20Scheme%202026-27.pdf",
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27",
    )
