from policyengine_uk.model_api import *


class has_converted_esa_award(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Entitled to a converted ESA award"
    documentation = (
        "Schedule 3 paragraph 19 of the Merton, Newham and Kingston schemes. "
        "Supply the support group separately for a converted support award."
    )
    reference = "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026"
