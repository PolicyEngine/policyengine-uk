from policyengine_uk.model_api import *


class firm_terminal_carry_back_profits_available_2_years_before(Variable):
    value_type = float
    entity = Firm
    label = "Firm profits of 2 years before available for a terminal loss"
    documentation = (
        "Taxable total profits of the company's second accounting year before "
        "the loss-making year that are still available to absorb a terminal "
        "loss (CTA 2010 s.39): the profits charged in that year, less any "
        "loss already set against it. Ring fence profits are left out. Enter "
        "0 for a year in which the company did not carry on the trade, or did "
        "so wholly outside the United Kingdom (s.37(6)). Charitable donations "
        "relief of the earlier year that the loss pushes out is not modelled. "
        "The model takes the period to be an April-to-March year. Read only "
        "where firm_ceased_trade is true. Amount supplied. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2010/4/section/39"
