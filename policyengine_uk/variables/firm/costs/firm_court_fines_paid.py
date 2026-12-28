from policyengine_uk.model_api import *


class firm_court_fines_paid(Variable):
    value_type = float
    entity = Firm
    label = "Fines imposed by criminal courts the firm paid"
    documentation = (
        "An amount supplied by the firm, not a computed rule: fines a "
        "criminal court in the United Kingdom imposed on the firm, such as "
        "those for health and safety offences or for not insuring against "
        "employers' liability. The law sets the sum case by case or only caps "
        "it, so no rate is applied and a maximum is not used. Leave out the "
        "victim surcharge, which has its own rows. The fine inputs of those "
        "rows only set the surcharge, so enter the fine here as well. A term "
        "of firm_penalties_and_awards through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/1974/37/section/33",
        "https://www.legislation.gov.uk/ukpga/1969/57/section/5",
    )
