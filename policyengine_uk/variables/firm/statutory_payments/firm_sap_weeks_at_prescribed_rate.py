from policyengine_uk.model_api import *


class firm_sap_weeks_at_prescribed_rate(Variable):
    value_type = float
    entity = Firm
    label = "Firm weeks of statutory adoption pay at the prescribed rate"
    documentation = (
        "Employee-weeks of statutory adoption pay paid at the lower of the "
        "prescribed rate and 90% of normal weekly earnings: the weeks after "
        "the first 6 of each pay period. They do not overlap "
        "firm_sap_weeks_at_earnings_related_rate. Count only weeks for "
        "which the payment was due: the employee met the continuous "
        "employment and lower earnings limit tests, which the model does "
        "not apply. Negative values count as 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "week"
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.171ZN",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/171ZN",
        ),
    ]
