from policyengine_uk.model_api import *


class firm_ssp_normal_weekly_earnings(Variable):
    value_type = float
    entity = Firm
    label = "Firm average normal weekly earnings of employees off sick"
    documentation = (
        "Average normal weekly earnings of the employees counted in "
        "firm_ssp_weeks, weighted by their weeks. From 6 April 2026 "
        "statutory sick pay is the lower of the weekly rate and 80% of "
        "these earnings, so it is 0 unless they are supplied. Negative "
        "values count as 0. Defaults to 0."
    )
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.obr.average_earnings"
    hidden_input = True
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.157",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/157",
        ),
    ]
