from policyengine_uk.model_api import *


class firm_low_paid_apprentice_hours(Variable):
    value_type = float
    entity = Firm
    label = "Firm hours worked by low-paid apprentices on the apprenticeship rate"
    documentation = (
        "Annual hours worked by the firm's low-paid apprentices to whom the "
        "apprenticeship rate applies: those under 19 or in the first 12 "
        "months of the apprenticeship (reg. 5). That rate displaces their "
        "age rate (reg. 4A(2)); other apprentices belong in the block for "
        "their age. firm_minimum_wage_cost compares "
        "firm_low_paid_apprentice_paybill, the pay for these hours, with "
        "the apprenticeship rate (reg. 4A(1)(d), "
        "gov.hmrc.minimum_wage.apprentice). Defaults to 0."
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
            title="National Minimum Wage Regulations 2015 reg. 4A(1)(d)",
            href="https://www.legislation.gov.uk/uksi/2015/621/regulation/4A",
        ),
        dict(
            title="National Minimum Wage Regulations 2015 reg. 5",
            href="https://www.legislation.gov.uk/uksi/2015/621/regulation/5",
        ),
    ]
