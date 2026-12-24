from policyengine_uk.model_api import *


class student_loan_balance(Variable):
    value_type = float
    entity = Person
    label = "Student loan balance"
    documentation = (
        "Outstanding student loan balance. "
        "When not provided, repayments are left uncapped."
    )
    definition_period = YEAR
    unit = GBP
    # Like mortgage_debt and consumer_debt. A balance grows with interest and
    # falls with repayments, so no index is exact. The government's forecast for
    # Plan 2 loans gives growth per borrower close to this, if the number of
    # borrowers keeps falling as it did in 2024-25 (#2946).
    uprating = "gov.economic_assumptions.indices.obr.per_capita.gdp"
    quantity_type = STOCK
    default_value = 0
