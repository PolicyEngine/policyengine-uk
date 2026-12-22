from policyengine_uk.model_api import *


class firm_fit_generation_tariff(Variable):
    value_type = float
    entity = Firm
    label = "Feed-in Tariff generation tariff for the year (£ per kWh)"
    documentation = (
        "The generation tariff, in pounds per kWh, that Ofgem's table for the "
        "year gives the firm's installation, by technology, capacity, "
        "eligibility date and, for solar PV, installation type and energy "
        "efficiency rating. The firm supplies it: the model does not look "
        "it up in the table. A firm with several installations supplies a "
        "kWh-weighted tariff or uses firm_feed_in_tariff_receipt_supplied. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
