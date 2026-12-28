from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_capacity_market_settlement_costs_levy_share(Variable):
    value_type = float
    entity = Firm
    label = "Firm's share of the Capacity Market settlement costs levy as a licensed supplier"
    documentation = (
        "For a licensed electricity supplier, its share, from 0 to 1, of the "
        "electricity all suppliers liable for the levy supplied in Great "
        "Britain in periods of high demand, as the Electricity Settlements "
        "Company works it out for the year. Each side leaves out electricity "
        "excluded for energy-intensive industries from 1 April 2024 and, "
        "from 6 November 2026, British Industrial Competitiveness Scheme "
        "excluded electricity. Values below 0 count as 0 and above 1 as 1. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    reference = "https://www.legislation.gov.uk/uksi/2014/3354/schedule/1"
