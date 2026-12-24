import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.carer_support_payment import only_education_bars
from policyengine_uk.utils.couple_carer_award import (
    limit_carer_benefit_to_one_partner,
    unlimited_carer_benefit_entitlement,
)


class carer_support_payment_pre_overlap(Variable):
    value_type = float
    entity = Person
    label = "Carer Support Payment before the overlapping-benefit reduction"
    documentation = (
        "The same-person couple restriction is applied before overlapping "
        "benefits, using the reported-award/head modelling convention described "
        "in the carer benefit assumptions. "
        "The Carer Support Payment component a carer in Scotland is entitled "
        "to before regulation 16(2) of the Carer Support Payment Regulations "
        "reduces it by an overlapping benefit. A carer whose payment is "
        "reduced to £0 keeps this underlying entitlement. "
        "carer_support_payment is the amount given. The earnings condition uses "
        "the existing annual Carer's Allowance net-earnings reader, spread "
        "evenly over 52 weeks. This approximates constant earnings; it cannot "
        "resolve the award-week or, from 16 November 2025, preceding-award-week "
        "assessment for varying earnings. The reader's standard-code PAYE and "
        "unrepresented care-charge/disregard assumptions also apply. "
        "Where education or training bars one partner "
        "(is_barred_from_carer_support_payment_by_education), the couple's one "
        "award can go to the other, unless an input says that the barred "
        "partner has a carer benefit all the same: that is then the couple's "
        "one award."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/asp/2018/9/part/4",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/3",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/4",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/5",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/14",
        "https://www.legislation.gov.uk/ssi/2023/302/schedule/2/paragraph/4",
    )

    def formula(person, period, parameters):
        candidate = person("carer_support_payment_pre_couple_limit", period)
        # The education bar leaves someone no candidate award, so the couple's
        # one award can pass to their partner. It can't where an input gives the
        # barred person a carer benefit (a payment, a Carer's Allowance amount
        # or the entitlement itself): they still hold the couple's one award.
        holds_award = only_education_bars(
            person, period, parameters
        ) & unlimited_carer_benefit_entitlement(person, period)
        if not holds_award.any():
            return limit_carer_benefit_to_one_partner(person, period, candidate)
        # Let them stand for it at the full rate, in the candidates' precision
        # so that equal awards tie, and then take their own amount away.
        rate = parameters(
            period
        ).gov.social_security_scotland.carer_support_payment.rate
        full_award = np.asarray(rate * WEEKS_IN_YEAR, dtype=candidate.dtype)
        award = limit_carer_benefit_to_one_partner(
            person, period, np.where(holds_award, full_award, candidate)
        )
        return np.where(holds_award, 0, award)
