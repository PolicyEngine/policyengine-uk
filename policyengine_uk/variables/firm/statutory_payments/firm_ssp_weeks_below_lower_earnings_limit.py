from policyengine_uk.model_api import *


class firm_ssp_weeks_below_lower_earnings_limit(Variable):
    value_type = float
    entity = Firm
    label = (
        "Firm employee-weeks of sickness of employees below the lower earnings limit"
    )
    documentation = (
        "Employee-weeks of sickness, counted as for firm_ssp_weeks, for "
        "employees whose normal weekly earnings are below the lower "
        "earnings limit. They get statutory sick pay only while "
        "gov.hmrc.statutory_payments.ssp.lower_earnings_limit_applies is "
        "false (from 6 April 2026). Negative values count as 0. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "week"
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 Sch 11 para 2(c), as at 5 April 2026",
            href="https://www.legislation.gov.uk/ukpga/1992/4/schedule/11/2026-04-05",
        ),
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.157",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/157",
        ),
    ]
