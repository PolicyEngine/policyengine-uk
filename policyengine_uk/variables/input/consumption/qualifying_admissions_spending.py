from policyengine_uk.model_api import *


class qualifying_admissions_spending(Variable):
    label = "Annual qualifying admissions excluding VAT"
    documentation = (
        "Enter recreation_consumption without VAT too. It caps this amount. "
        "Include taxable Group 16 admissions "
        "in 2020-21 and 2021-22. In 2026-27 include only Group 18 child or "
        "family show tickets and listed attractions. Exclude sport, physical "
        "education or recreation and exempt tickets. Enter net annual spend. "
        "Use actual reduced-period totals for known eligible admission dates."
    )
    entity = Household
    value_type = float
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
    reference = [
        "https://www.legislation.gov.uk/uksi/2020/728/made",
        "https://www.legislation.gov.uk/uksi/2026/576/made",
    ]
