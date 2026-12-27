from policyengine_uk.model_api import *


class firm_low_paid_hours(Variable):
    value_type = float
    entity = Firm
    label = "Firm hours worked by low-paid adult workers"
    documentation = (
        "Annual hours worked by the firm's low-paid adult workers, the block "
        "whose pay firm_minimum_wage_cost compares with the adult minimum "
        "wage (the national living wage). firm_low_paid_paybill is the pay "
        "for these hours. Workers aged under 21 and apprentices on the "
        "apprenticeship rate have their own blocks, such as "
        "firm_low_paid_18_to_20_hours. In years when the adult rate starts "
        "above 21, workers aged 21 to 22 and 23 to 24 also have their own "
        "blocks (firm_low_paid_21_to_22_hours and "
        "firm_low_paid_23_to_24_hours) and are left out here. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "hour"
    reference = [
        dict(
            title="National Minimum Wage Act 1998 s.1",
            href="https://www.legislation.gov.uk/ukpga/1998/39/section/1",
        ),
    ]
