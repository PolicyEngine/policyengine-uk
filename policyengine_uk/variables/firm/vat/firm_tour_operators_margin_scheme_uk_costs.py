from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_tour_operators_margin_scheme_uk_costs(Variable):
    label = "Costs of bought-in travel enjoyed in the UK, for the tour operators' margin scheme"
    documentation = (
        "The VAT-inclusive cost of the bought-in travel services in "
        "firm_tour_operators_margin_scheme_sales that are enjoyed in the "
        "UK (VAT Notice 709/5 section 9, step 2). The margin on them is "
        "standard-rated. Before 2021, travel enjoyed in the EU was "
        "standard-rated as well, so enter its cost here for those years. "
        "No input VAT is recoverable on these costs (Notice 709/5 para "
        "4.4), so leave their VAT out of firm_input_vat. Defaults to 0; "
        "negative values are read as 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = GBP
    reference = "https://www.gov.uk/government/publications/vat-notice-7095-tour-operators-margin-scheme/vat-notice-7095-tour-operators-margin-scheme"
