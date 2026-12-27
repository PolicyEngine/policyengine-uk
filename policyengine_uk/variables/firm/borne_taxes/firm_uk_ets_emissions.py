from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_uk_ets_emissions(Variable):
    value_type = float
    entity = Firm
    label = "Emissions for which the firm surrenders UK ETS allowances"
    documentation = (
        "Tonnes of carbon dioxide equivalent of the firm's emissions in the "
        "year for which it must surrender UK Emissions Trading Scheme "
        "allowances, one per tonne: an installation's reportable emissions, an "
        "aircraft operator's aviation emissions and, from 1 July 2026, a ship "
        "operator's maritime emissions (Greenhouse Gas Emissions Trading Scheme"
        " Order 2020 arts. 27 and 34). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "tonne CO2e"
    reference = "https://www.legislation.gov.uk/uksi/2020/1265/article/27"
