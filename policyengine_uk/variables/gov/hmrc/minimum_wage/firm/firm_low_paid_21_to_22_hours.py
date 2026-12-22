from policyengine_uk.model_api import *


class firm_low_paid_21_to_22_hours(Variable):
    value_type = float
    entity = Firm
    label = "Firm hours worked by low-paid workers aged 21 and 22"
    documentation = (
        "Annual hours worked by the firm's low-paid workers aged 21 and 22 to "
        "whom the apprenticeship rate does not apply. "
        "firm_minimum_wage_cost compares firm_low_paid_21_to_22_paybill, the "
        "pay for these hours, with the rate gov.hmrc.minimum_wage.non_apprentice "
        "gives at age 21: the reg. 4A(1)(a) rate from April 2016 to March 2024 (for "
        "ages 21 to 24 until March 2021, then 21 and 22), and the adult rate before "
        "and after. "
        "Workers in this block go here and not in firm_low_paid_hours. "
        "Defaults to 0, which leaves them in the adult block at the adult rate."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "hour"
    reference = [
        dict(
            title="National Minimum Wage Act 1998 s.1",
            href="https://www.legislation.gov.uk/ukpga/1998/39/section/1",
        ),
        dict(
            title="National Minimum Wage Regulations 2015 reg. 4A(1)(a), as at 1 April 2018",
            href="https://www.legislation.gov.uk/uksi/2015/621/regulation/4A/2018-04-01",
        ),
        dict(
            title="National Minimum Wage (Amendment) Regulations 2021, regulation 2(3)",
            href="https://www.legislation.gov.uk/uksi/2021/329/made",
        ),
    ]
