from policyengine_uk.model_api import *


class firm_spbp_weeks(Variable):
    value_type = float
    entity = Firm
    label = "Firm weeks of statutory parental bereavement pay"
    documentation = (
        "Employee-weeks of statutory parental bereavement pay, paid at the "
        "lower of the prescribed rate and 90% of normal weekly earnings. "
        "Count only weeks for which the payment was due: the employee met "
        "the continuous employment and lower earnings limit tests, which "
        "the model does not apply. For employees in Northern Ireland, count "
        "only weeks for children who died on or after 6 April 2022, when the "
        "payment started there; from 6 April 2026 they need no minimum "
        "service, only the earnings test, and miscarriages count. Negative "
        "values count as 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "week"
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.171ZZ9",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/171ZZ9",
        ),
        dict(
            title="The Statutory Parental Bereavement Pay (General) (No. 2) Regulations (Northern Ireland) 2023 (SR 2023/155) reg 2",
            href="https://www.legislation.gov.uk/nisr/2023/155/regulation/2",
        ),
        dict(
            title="The Statutory Parental Bereavement Pay (Employment and Earnings) (Amendment) Regulations (Northern Ireland) 2026 (SR 2026/74) reg 2",
            href="https://www.legislation.gov.uk/nisr/2026/74/regulation/2",
        ),
    ]
