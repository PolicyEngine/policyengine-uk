from policyengine_uk.model_api import *


class firm_low_paid_under_18_hours(Variable):
    value_type = float
    entity = Firm
    label = "Firm hours worked by low-paid workers aged under 18"
    documentation = (
        "Annual hours worked by the firm's low-paid workers aged under 18 "
        "to whom the apprenticeship rate does not apply. "
        "firm_minimum_wage_cost compares firm_low_paid_under_18_paybill, "
        "the pay for these hours, with the under-18 rate (reg. 4A(1)(c), "
        "the first age band of gov.hmrc.minimum_wage.non_apprentice). "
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
            title="National Minimum Wage Regulations 2015 reg. 4A(1)(c)",
            href="https://www.legislation.gov.uk/uksi/2015/621/regulation/4A",
        ),
    ]
