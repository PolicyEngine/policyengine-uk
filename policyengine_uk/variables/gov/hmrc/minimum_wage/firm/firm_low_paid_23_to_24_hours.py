from policyengine_uk.model_api import *


class firm_low_paid_23_to_24_hours(Variable):
    value_type = float
    entity = Firm
    label = "Firm hours worked by low-paid workers aged 23 and 24"
    documentation = (
        "Annual hours worked by the firm's low-paid workers aged 23 and 24 to "
        "whom the apprenticeship rate does not apply. "
        "firm_minimum_wage_cost compares firm_low_paid_23_to_24_paybill, the "
        "pay for these hours, with the rate gov.hmrc.minimum_wage.non_apprentice "
        "gives at age 23: the reg. 4A(1)(a) rate from April 2016 to March 2021, and "
        "the national living wage from April 2021 (S.I. 2021/329), so from then this "
        "block and the adult block cost the same. "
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
