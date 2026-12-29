from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_cfd_supplier_obligation_rate(Variable):
    value_type = float
    entity = Firm
    label = "Contracts for Difference supplier obligation rate on the firm's bill"
    documentation = (
        "Pounds per megawatt hour that the firm bears for the Contracts for "
        "Difference supplier obligation through its electricity bill. The Low "
        "Carbon Contracts Company sets an interim levy rate each quarter and a "
        "reserve amount, reconciled later (Contracts for Difference "
        "(Electricity Supplier Obligations) Regulations 2014); no yearly rate "
        "is published on an official page, and from November 2026 the Exchequer "
        "funds part of the cost. So the model holds the shape of the charge and "
        "the firm supplies the rate: it is an amount supplied, not a rate the "
        "model computes. It is charged on firm_electricity_kwh less any exempt "
        "share. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2014/2014/contents"
