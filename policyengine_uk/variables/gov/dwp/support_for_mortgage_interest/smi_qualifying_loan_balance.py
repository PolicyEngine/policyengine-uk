from policyengine_uk.model_api import *


class smi_qualifying_loan_balance(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    label = "Qualifying loan balance for Support for Mortgage Interest"
    documentation = (
        "The benefit unit's share of the outstanding capital on qualifying "
        "mortgages and other qualifying loans for the home it occupies. Use "
        "the amount at the last statutory balance assessment and enter any "
        "qualifying disability adaptation balance separately."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/3/2026-04-06",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/11/2026-04-06",
        "https://www.legislation.gov.uk/uksi/2017/725/schedule/1/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/11/2026-04-06",
    )
