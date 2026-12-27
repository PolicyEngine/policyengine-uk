from policyengine_uk.model_api import *


class firm_england_nhs_treatment_income(Variable):
    value_type = float
    entity = Firm
    label = "NHS-funded treatment income (England)"
    documentation = (
        "An amount supplied, not a computed rule: income the firm received "
        "in the year as an independent provider of NHS-funded treatment "
        "commissioned under the NHS Payment Scheme in England. Prices are "
        "set in a workbook with a market forces factor and local agreement. "
        "NHS-funded nursing care, GP, dental, pharmacy and sight test "
        "income, the education and training tariff and council fees for "
        "adult social care are in their own inputs and left out here. "
        "Revenue for a service sold to the state, not support: a term of "
        "the firm_public_service_income memo, which is in no total. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.england.nhs.uk/publication/2026-27-nhs-payment-scheme/"
