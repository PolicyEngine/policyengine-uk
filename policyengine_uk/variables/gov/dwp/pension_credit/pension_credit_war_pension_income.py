from policyengine_uk.model_api import *


class pension_credit_war_pension_income(Variable):
    label = "War pension income counted for Pension Credit"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    documentation = (
        "The claimant's and partner's war disablement pensions, war widow's or "
        "widower's pensions and Armed Forces Compensation Scheme guaranteed "
        "income payments. The model applies the Schedule IV paragraph 1 "
        "disregard of £10 a week to each of its two input amounts per person. "
        "The afcs input combines Armed Forces Compensation Scheme payments "
        "and war disablement pensions. The war_widows_pension input holds "
        "war widow's or widower's pensions. Any unused disregard stays with "
        "its input and person. Dependants' and other benefit-unit "
        "members' payments do not count (State Pension Credit Act 2002 s.5; "
        "reg. 14). Not modelled: Sch. IV para. 1(cc), under which the unused "
        "part of the £10 on a guaranteed income payment abated below £10 by a "
        "pension or payment within article 31(1)(a) or (b) of the Armed Forces "
        "and Reserve Forces (Compensation Scheme) Order 2005 (an Armed Forces "
        "Pension Scheme pension or Early Departure Scheme payment) comes off "
        "that pension or payment; the "
        "components that Sch. IV paras 2 to 6 and 12 disregard in full; and "
        "reg. 15(5)(a) and (ab) payments that count in full. The data cannot "
        "separate any of them."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/15",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/14",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/15",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/IV/paragraph/1",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.pension_credit.income
        person = benunit.members
        disregard = p.war_pension_disregard * WEEKS_IN_YEAR
        counted = 0
        for payment in ["afcs", "war_widows_pension"]:
            counted += max_(person(payment, period) - disregard, 0)
        return benunit.sum(counted * person("is_claimant_or_partner", period))
