from policyengine_uk.model_api import *


class firm_low_paid_21_to_22_paybill(Variable):
    value_type = float
    entity = Firm
    label = "Firm paybill of low-paid workers aged 21 and 22"
    documentation = (
        "Pay for the hours in firm_low_paid_21_to_22_hours, included in "
        "firm_paybill. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        dict(
            title="National Minimum Wage Act 1998 s.1",
            href="https://www.legislation.gov.uk/ukpga/1998/39/section/1",
        ),
        dict(
            title="National Minimum Wage Regulations 2015 reg. 4A(1)(a), as at 1 April 2018",
            href="https://www.legislation.gov.uk/uksi/2015/621/regulation/4A/2018-04-01",
        ),
    ]
