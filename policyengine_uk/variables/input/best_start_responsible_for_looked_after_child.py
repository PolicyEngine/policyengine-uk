from policyengine_uk.model_api import *


class best_start_responsible_for_looked_after_child(Variable):
    label = "Family responsible for a looked-after child for Best Start Grant"
    documentation = (
        "Enter true on the child if the family has a qualifying kinship "
        "arrangement or other responsibility under regulation 9 that the "
        "model cannot see. This includes a child recognised as a dependant "
        "in the family's Child Benefit, Universal Credit, Pension Credit or "
        "historical Child Tax Credit award, even if a child limit reduces "
        "the payment. Receiving a benefit for another child is not enough. "
        "Leave blank for ordinary council-funded foster care. Without an "
        "entry, only recorded adoption or approved kinship placements count "
        "among looked-after children."
    )
    value_type = bool
    default_value = False
    entity = Person
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2018/370/regulation/9",
        "https://www.legislation.gov.uk/ssi/2018/370/regulation/10",
    )
