from policyengine_uk.model_api import *


class firm_sncp_weeks(Variable):
    value_type = float
    entity = Firm
    label = "Firm weeks of statutory neonatal care pay"
    documentation = (
        "Employee-weeks of statutory neonatal care pay, paid at the lower "
        "of the prescribed rate and 90% of normal weekly earnings. Count "
        "only weeks for which the payment was due: the employee met the "
        "continuous employment and lower earnings limit tests, which the "
        "model does not apply. Leave out employees who work in Northern "
        "Ireland, where the payment is not available. Negative "
        "values count as 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "week"
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.171ZZ19",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/171ZZ19",
        ),
    ]
