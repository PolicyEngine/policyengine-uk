from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.social_security_scotland._carer_award_weeks import (
    carer_award_weeks,
)
from policyengine_uk.utils.couple_carer_award import limit_carer_benefit_to_one_partner


class carer_support_payment_pre_overlap(Variable):
    value_type = float
    entity = Person
    label = "Carer Support Payment before the overlapping-benefit reduction"
    documentation = (
        "The modelled annual underlying entitlement before the "
        "overlapping-benefit reduction in regulation 16(2). The model sums "
        "the underlying awards when paired award-week inputs are available. "
        "With annual inputs, when the model "
        "treats two partners as caring for the same person, it selects the "
        "larger eligible candidate amount. Among tied candidates it prefers "
        "a reported recipient, then the benefit-unit head, then the older "
        "partner. It uses member order to break age ties. Regulations 5 and "
        "24 govern entitlement when carers share a cared-for person. "
        "The earnings assumptions come from "
        "carer_support_payment_pre_couple_limit and the Carer's Allowance "
        "net-earnings calculation. A carer can keep underlying entitlement "
        "when carer_support_payment is £0 after the overlap reduction."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/asp/2018/9/section/28",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/5",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/24",
    )

    def formula(person, period, parameters):
        candidate = person("carer_support_payment_pre_couple_limit", period)
        annual_award = limit_carer_benefit_to_one_partner(person, period, candidate)
        weeks = carer_award_weeks(person, period)
        if weeks is None:
            return annual_award
        return where(weeks.has_schedule, weeks.underlying, annual_award)
