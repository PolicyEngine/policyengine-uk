from policyengine_uk.model_api import *


class firm_low_paid_18_to_20_hours(Variable):
    value_type = float
    entity = Firm
    label = "Firm hours worked by low-paid workers aged 18 to 20"
    documentation = (
        "Annual hours worked by the firm's low-paid workers aged 18 to 20 "
        "to whom the apprenticeship rate does not apply. "
        "firm_minimum_wage_cost compares firm_low_paid_18_to_20_paybill, "
        "the pay for these hours, with the 18 to 20 rate (reg. 4A(1)(b), "
        "the second age band of gov.hmrc.minimum_wage.non_apprentice). "
        "Defaults to 0."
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
            title="National Minimum Wage Regulations 2015 reg. 4A(1)(b)",
            href="https://www.legislation.gov.uk/uksi/2015/621/regulation/4A",
        ),
    ]
