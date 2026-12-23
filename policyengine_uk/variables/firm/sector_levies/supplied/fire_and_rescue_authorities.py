from policyengine_uk.model_api import *


class firm_fire_service_charges_paid(Variable):
    value_type = float
    entity = Firm
    label = "Fire and rescue service charges"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the charges "
        "the firm paid fire and rescue authorities in England and Wales for "
        "chargeable special services and persistent false alarms from "
        "malfunctioning or misinstalled warning equipment at its premises "
        "(Fire and Rescue Services Act 2004 ss18A to 18C). Each authority "
        "sets its own charges, capped at cost. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/21/section/18A"
