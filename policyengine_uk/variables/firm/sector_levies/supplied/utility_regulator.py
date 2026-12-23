from policyengine_uk.model_api import *


class firm_utility_regulator_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Utility Regulator licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the licence "
        "fees the Utility Regulator invoiced the firm for the year under "
        "the licence fee conditions of its electricity and gas licences in "
        "Northern Ireland (electricity methodology 2016, gas methodology "
        "2022). They share the Regulator's costs among licensees by "
        "registered capacity, quantity supplied or volumes conveyed, "
        "subject to a minimum fee per licence; the yearly cost totals and "
        "sector bases are not published. A term of firm_statutory_fees "
        "through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.uregni.gov.uk/files/uregni/documents/2022-08/Electricity%20%282016%29%20and%20gas%20%282022%29%20licence%20fee%20methodologies.pdf"
