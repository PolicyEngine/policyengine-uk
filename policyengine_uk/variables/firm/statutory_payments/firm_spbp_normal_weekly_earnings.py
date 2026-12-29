from policyengine_uk.model_api import *


class firm_spbp_normal_weekly_earnings(Variable):
    value_type = float
    entity = Firm
    label = "Firm average normal weekly earnings of employees paid statutory parental bereavement pay"
    documentation = (
        "Average normal weekly earnings of the employees paid statutory "
        "parental bereavement pay, weighted by their weeks. "
        "Must be above 0 where the weeks are and the payment is in force: the "
        "formula raises an error otherwise. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.171ZZ9",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/171ZZ9",
        ),
    ]
