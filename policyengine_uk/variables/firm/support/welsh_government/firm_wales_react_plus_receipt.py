from policyengine_uk.model_api import *


class firm_wales_react_plus_receipt(Variable):
    value_type = float
    entity = Firm
    label = "ReAct+ employer wage support received"
    documentation = (
        "An amount supplied, not a computed rule: wage support the firm "
        "received in the year from the Welsh Government's ReAct+ programme "
        "for recruiting an eligible person, up to £4,000 per recruit; the "
        "cap is not coded. Grants to the recruit are not the firm's. The "
        "programme is being replaced gradually by the Employability Support "
        "Programme, with no closing date stated. Exchequer support: a term "
        "of firm_exchequer_support_received. It is not netted off any tax. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://workingwales.gov.wales/how-we-can-help/react-plus"
