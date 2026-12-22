from policyengine_uk.model_api import *


class firm_sap_weeks_at_earnings_related_rate(Variable):
    value_type = float
    entity = Firm
    label = "Firm weeks of statutory adoption pay at the earnings-related rate"
    documentation = (
        "Employee-weeks of statutory adoption pay paid at 90% of normal "
        "weekly earnings with no cap: the first 6 weeks of each pay period. "
        "Count only weeks for which the payment was due: the employee met "
        "the continuous employment and lower earnings limit tests, which "
        "the model does not apply. Negative values count as 0. Defaults to "
        "0."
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
