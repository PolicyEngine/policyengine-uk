from policyengine_uk.model_api import *


class firm_spp_normal_weekly_earnings(Variable):
    value_type = float
    entity = Firm
    label = (
        "Firm average normal weekly earnings of employees paid statutory paternity pay"
    )
    documentation = (
        "Average normal weekly earnings of the employees paid statutory "
        "paternity pay, weighted by their weeks. Negative values count as "
        "0. Defaults to 0."
    )
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.obr.average_earnings"
    hidden_input = True
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.171ZE",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/171ZE",
        ),
    ]
