from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_capacity_market_charge_rate(Variable):
    value_type = float
    entity = Firm
    label = "Capacity Market supplier charge rate on the firm's bill"
    documentation = (
        "Pounds per megawatt hour that the firm bears for the Capacity Market "
        "supplier charge through its electricity bill. The charge is set by "
        "each supplier's share of demand from 4pm to 7pm on working days in "
        "November to February (Electricity Capacity (Supplier Payment etc.) "
        "Regulations 2014 regs. 2 and 6); the firm's rate is its average over "
        "its whole year's use. So the model holds the shape of the charge and "
        "the firm supplies the rate: it is an amount supplied, not a rate the "
        "model computes. It is charged on firm_electricity_kwh less any exempt "
        "share. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2014/3354/regulation/6"
