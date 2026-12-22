from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fit_levelisation_rate(Variable):
    value_type = float
    entity = Firm
    label = "Feed-in Tariffs levelisation rate on the firm's bill"
    documentation = (
        "Pounds per megawatt hour that the firm bears for the Feed-in Tariffs "
        "levelisation through its electricity bill. Ofgem shares the scheme's "
        "cost by each supplier's share of relevant electricity (Feed-in Tariffs "
        "Order 2012 art. 27) and publishes no rate per megawatt hour. So the "
        "model holds the shape of the charge and the firm supplies the rate: it "
        "is an amount supplied, not a rate the model computes. It is charged on "
        "firm_electricity_kwh less any exempt share. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2012/2782/article/27"
