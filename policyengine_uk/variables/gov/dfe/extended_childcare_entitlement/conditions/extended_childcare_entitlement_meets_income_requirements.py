from policyengine_uk.model_api import *


class extended_childcare_entitlement_meets_income_requirements(Variable):
    value_type = bool
    entity = Person
    label = "Income eligible for the extended childcare entitlement"
    documentation = (
        "Whether this person expects at least the minimum income from work "
        "(SI 2022/1134 reg 18) and adjusted net income of no more than the "
        "limit (regs 14(3)(c)(i) and 15(3)(b)(i)). The minimum does not apply "
        "to a parent on leave (reg 16(3); see "
        "extended_childcare_entitlement_on_specified_leave), "
        "or to a self-employed person in a start-up period (reg 17(3)(b)), "
        "read from tax_free_childcare_self_employment_start_up_period. SI "
        "2016/1257 regs 7 and 8 said the same before December 2022. The "
        "£100,000 limit applies to both, except as in "
        "extended_childcare_entitlement_critical_worker_income_exception."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/14",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/16",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/17",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/18",
        "https://www.legislation.gov.uk/uksi/2016/1257/regulation/7/made",
        "https://www.legislation.gov.uk/uksi/2016/1257/regulation/8/made",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.extended_childcare_entitlement

        # Regs 16(3) and 17(3): no minimum on specified leave or in a
        # self-employed start-up period.
        minimum_income_met_or_waived = (
            person("extended_childcare_entitlement_meets_minimum_income", period)
            | person("extended_childcare_entitlement_on_specified_leave", period)
            | person("tax_free_childcare_self_employment_start_up_period", period)
        )

        # Regs 14(3)(c)(i) and 15(3)(b)(i): the person must not expect adjusted
        # net income to exceed the limit.
        ani = person("adjusted_net_income", period)
        within_income_limit = (ani <= p.income.limit) | person(
            "extended_childcare_entitlement_critical_worker_income_exception", period
        )

        return minimum_income_met_or_waived & within_income_limit
