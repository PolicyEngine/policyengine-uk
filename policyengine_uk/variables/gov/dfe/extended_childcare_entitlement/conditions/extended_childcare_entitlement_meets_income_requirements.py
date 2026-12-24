from policyengine_uk.model_api import *


class extended_childcare_entitlement_meets_income_requirements(Variable):
    value_type = bool
    entity = Person
    label = "Income eligible for the extended childcare entitlement"
    documentation = (
        "Whether this person expects at least the minimum income from work "
        "(SI 2022/1134 reg 18) and adjusted net income of no more than the "
        "limit (regs 14(3)(c)(i) and 15(3)(b)(i)). The minimum does not apply "
        "to a parent on parental or sick leave or statutory pay for it (reg "
        "16(3)), read from tax_free_childcare_qualifying_temporary_absence, "
        "or to a self-employed person in a start-up period (reg 17(3)(b)), "
        "read from tax_free_childcare_self_employment_start_up_period. SI "
        "2016/1257 regs 7 and 8 said the same before December 2022. The "
        "£100,000 limit applies to both."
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

        # Calculate eligible income by summing countable sources
        yearly_eligible_income = add(person, period, p.income.countable_sources)
        quarterly_income = yearly_eligible_income / 4

        # Get minimum wage rate using existing variable
        min_wage_rate = person("minimum_wage", period)

        # Reg 18(1): expected income over the three-month relevant period must
        # be equal to or greater than the minimum weekly income (16 hours at
        # the person's minimum wage) times the number of weeks (13).
        required_threshold = min_wage_rate * p.minimum_weekly_hours * 13

        # Regs 14(3)(c)(i) and 15(3)(b)(i): the person must not expect adjusted
        # net income to exceed the limit.
        ani = person("adjusted_net_income", period)

        # Regs 16(3) and 17(3): no minimum on specified leave or in a
        # self-employed start-up period. The same facts as Tax-Free Childcare
        # (SI 2015/448 regs 11 and 12), so the same inputs.
        minimum_income_waived = person(
            "tax_free_childcare_qualifying_temporary_absence", period
        ) | person("tax_free_childcare_self_employment_start_up_period", period)

        return ((quarterly_income >= required_threshold) | minimum_income_waived) & (
            ani <= p.income.limit
        )
