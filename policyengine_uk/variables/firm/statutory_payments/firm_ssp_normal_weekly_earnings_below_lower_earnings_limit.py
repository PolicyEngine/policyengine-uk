from policyengine_uk.model_api import *


class firm_ssp_normal_weekly_earnings_below_lower_earnings_limit(Variable):
    value_type = float
    entity = Firm
    label = "Firm average normal weekly earnings of employees off sick below the lower earnings limit"
    documentation = (
        "Average normal weekly earnings of the employees counted in "
        "firm_ssp_weeks_below_lower_earnings_limit, weighted by their "
        "weeks. "
        "From 6 April 2026 they must be above 0 where the weeks are: the "
        "formula raises an error otherwise. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.157",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/157",
        ),
    ]
