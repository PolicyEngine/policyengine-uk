from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_tour_operators_margin_scheme_non_uk_costs(Variable):
    label = "Costs of bought-in travel enjoyed outside the UK, for the tour operators' margin scheme"
    documentation = (
        "The VAT-inclusive cost of the bought-in travel services in "
        "firm_tour_operators_margin_scheme_sales that are enjoyed outside "
        "the UK (VAT Notice 709/5 section 9, step 3). The margin on them is "
        "zero-rated (para 4.8). Defaults to 0; negative values are read as "
        "0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = GBP
    reference = "https://www.gov.uk/government/publications/vat-notice-7095-tour-operators-margin-scheme/vat-notice-7095-tour-operators-margin-scheme"
