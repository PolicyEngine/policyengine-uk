from policyengine_uk.model_api import *
from policyengine_uk.utils.couple_carer_award import (
    elect_carer,
    election_already_settled,
)


class is_elected_couple_carer(Variable):
    value_type = bool
    entity = Person
    label = "Partner a couple elect as the carer of the person they both care for"
    documentation = (
        "For two partners who care for the same severely disabled person "
        "(partners_care_for_same_severely_disabled_person), the one they "
        "elect. Only one of them can have Carer's Allowance, Carer Support "
        "Payment or the Universal Credit carer element for that person, and "
        "the law lets them choose. The model assumes that a couple knows its "
        "best choice. Where both could have the carer benefit, it works out "
        "the couple's taxes and benefits with each partner as the carer and "
        "takes the larger total. It does the same where only one could have "
        "it but the other cares, and so could have the Universal Credit carer "
        "element instead (from 2016-17), and where neither has the benefit, "
        "both care and a child is under 5, because free childcare can depend "
        "on who has the carer element. A benefit reported for one partner "
        "stays with that partner, unless the other's award is larger under "
        "the earnings taper. If the totals are within a penny, it takes the "
        "partner with the larger award before overlapping benefits, then a "
        "reported award, then a stated head of the family (for the carer "
        "benefit), then the elder, then whoever earns too little for the free "
        "childcare hours, whoever earns less, whoever works fewer hours, a "
        "stated head of the family or household, and then the first other "
        "fact entered for the two that differs. The order they are listed in "
        "never decides. True for one partner in each such couple, whether or "
        "not either has a benefit, and for both in one case. Where the couple "
        "care for the same person only by default, not because an input says "
        "so, they may care for two people. From 2016-17 one partner can then "
        "have the benefit and the other the carer element. The model keeps "
        "that, and marks both, unless an election leaves them with more. If "
        "the one elected cares but could not have the carer benefit, the "
        "other has none either. To state the couple's own choice, set this to "
        "true for one partner and false for the other, or to true for both."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/70",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/70",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/5",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/29",
    )

    def formula(person, period, parameters):
        settled = election_already_settled(person, period)
        if settled is not None:
            return settled
        return elect_carer(person, period, parameters)
