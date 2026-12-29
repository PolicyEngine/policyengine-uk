from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_nuclear_rab_supplier_obligation_rate(Variable):
    value_type = float
    entity = Firm
    label = "Nuclear regulated asset base supplier obligation rate on the firm's bill"
    documentation = (
        "Pounds per megawatt hour that the firm bears for the nuclear regulated "
        "asset base (Sizewell C) supplier obligation through its electricity "
        "bill. The revenue collection counterparty sets an interim levy rate "
        "each quarter and a reserve amount (Nuclear Regulated Asset Base Model "
        "(Revenue Collection) Regulations 2023); no yearly rate is published on "
        "an official page. So the model holds the shape of the charge and the "
        "firm supplies the rate: it is an amount supplied, not a rate the model "
        "computes. It is charged on firm_electricity_kwh less any exempt share. "
        "It is charged from 2025-26 only "
        "(gov.desnz.nuclear_rab.supplier_obligation.in_force): the first charging "
        "year began on 4 November 2025, and a rate supplied for an earlier year "
        "is not used. For 2025-26 supply the average over the whole year. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2023/254/contents"
