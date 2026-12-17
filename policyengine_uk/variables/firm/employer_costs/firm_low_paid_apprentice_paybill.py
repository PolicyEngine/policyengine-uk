from policyengine_uk.model_api import *


class firm_low_paid_apprentice_paybill(Variable):
    value_type = float
    entity = Firm
    label = "Firm paybill of low-paid apprentices on the apprenticeship rate"
    documentation = (
        "Pay for the hours in firm_low_paid_apprentice_hours, included in "
        "firm_paybill. Defaults to 0."
    )
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.obr.national_living_wage"
    hidden_input = True
    unit = GBP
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
