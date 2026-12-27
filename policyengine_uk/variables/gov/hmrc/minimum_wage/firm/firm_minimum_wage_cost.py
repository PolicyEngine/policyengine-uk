from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_employer_ni import (
    minimum_wage_cost,
)


class firm_minimum_wage_cost(Variable):
    value_type = float
    entity = Firm
    label = "Firm cost of meeting the minimum wage"
    documentation = (
        "The extra pay the firm needs to bring its low-paid workers up to "
        "their minimum wage rates, summed over six blocks, each the rate "
        "times the block's hours less its pay, floored at zero: adults "
        "(firm_low_paid_hours and firm_low_paid_paybill) at the national "
        "living wage, the top age band of gov.hmrc.minimum_wage.non_apprentice; "
        "workers aged 23 and 24, 21 and 22, 18 to 20 and under 18 at that "
        "scale's rate at ages 23, 21, 18 and 0; and apprentices on the "
        "apprenticeship rate at gov.hmrc.minimum_wage.apprentice. "
        "It is a cost to the firm, not a tax. It raises the paybill in "
        "firm_paybill_after_minimum_wage, through which the apprenticeship "
        "levy and the default employer National Insurance and auto-enrolment "
        "approximations rise. The rates are read at 30 April, the rates for "
        "the fiscal year that starts that April. Each block is treated as "
        "paid its average hourly wage, so the cost is understated where pay "
        "within it varies: hours paid above the rate offset hours paid "
        "below it in the same block, though not in another block. Negative "
        "inputs count as 0. The rates in the model start in October 2010, "
        "so the cost is 0 for 2010 and earlier. The 21 and 22 and the 23 "
        "and 24 blocks carry the lower reg. 4A(1)(a) rate for ages 21 to 24 "
        "(April 2016 to March 2021) and 21 and 22 (April 2021 to March "
        "2024); in other years they take the adult rate. Left at their "
        "default of 0, those workers stay in the adult block, which "
        "overstates the cost in those years."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="National Minimum Wage Act 1998 s.1",
            href="https://www.legislation.gov.uk/ukpga/1998/39/section/1",
        ),
        dict(
            title="National Minimum Wage Regulations 2015 reg. 4",
            href="https://www.legislation.gov.uk/uksi/2015/621/regulation/4",
        ),
        dict(
            title="National Minimum Wage Regulations 2015 reg. 4A(1)(b)-(d) and (2)",
            href="https://www.legislation.gov.uk/uksi/2015/621/regulation/4A",
        ),
        dict(
            title="National Minimum Wage Regulations 2015 reg. 4A(1)(a), as at 1 April 2018 (omitted from 1 April 2024)",
            href="https://www.legislation.gov.uk/uksi/2015/621/regulation/4A/2018-04-01",
        ),
        dict(
            title="National Minimum Wage (Amendment) Regulations 2021, regulation 2(3)",
            href="https://www.legislation.gov.uk/uksi/2021/329/made",
        ),
        dict(
            title="National Minimum Wage Regulations 2015 reg. 5",
            href="https://www.legislation.gov.uk/uksi/2015/621/regulation/5",
        ),
    ]

    def formula(firm, period, parameters):
        return minimum_wage_cost(firm, period, parameters(period))
