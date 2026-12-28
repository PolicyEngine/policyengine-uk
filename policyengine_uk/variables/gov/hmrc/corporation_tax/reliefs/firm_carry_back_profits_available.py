from policyengine_uk.model_api import *


class firm_carry_back_profits_available(Variable):
    value_type = float
    entity = Firm
    label = "Firm earlier-year profits available for trading loss carry-back"
    documentation = (
        "Taxable total profits of the company's accounting period in the 12 "
        "months before the loss-making year (CTA 2010 s.37(3)(b)) that are "
        "still available to absorb a trading loss carried back: the profits "
        "charged in that year, less any loss already carried back to it from "
        "a later year. Ring fence profits are left out. Enter 0 for a year in "
        "which the company did not carry on the trade, or did so wholly "
        "outside the United Kingdom (s.37(6)). Charitable donations relief of "
        "the earlier year that the loss pushes out is not modelled. The model "
        "takes the earlier period to be the previous April-to-March year, "
        "taxed at that year's rates and limits. Amount supplied. Defaults to "
        "0, so no loss is carried back."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2010/4/section/37"
