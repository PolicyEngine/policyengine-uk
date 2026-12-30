from policyengine_uk.model_api import *


class carers_allowance_care_charges(Variable):
    label = "care charges a carer pays while at work"
    documentation = (
        "What this carer pays in the year for someone to look after the "
        "disabled person they care for, or a child under 16 for whom they or "
        "their partner get Child Benefit, because the carer is at work. Leave "
        "out charges by a close relative (a parent, child, brother, sister or "
        "partner) of the carer or of the disabled person. Carer's Allowance "
        "and Carer Support Payment take these charges off the carer's "
        "earnings before testing them against the earnings limit. The model "
        "includes Northern Ireland from 2015-16."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"
    reference = (
        "https://www.legislation.gov.uk/uksi/1996/2745/schedule/3",
        "https://www.legislation.gov.uk/ssi/2023/302/schedule/2/paragraph/15",
    )
