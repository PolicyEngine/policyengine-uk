from policyengine_uk.model_api import *


class pension_credit_eligible_housing_costs(Variable):
    value_type = float
    entity = BenUnit
    label = "Eligible housing costs for Pension Credit"
    definition_period = YEAR
    unit = GBP
    default_value = 0
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/schedule/II/paragraph/13"
    documentation = (
        "Annual family share of eligible Schedule II paragraph 13 costs, such as "
        "ground rent on a long tenancy and eligible service charges, after paragraph "
        "13 exclusions and before non-dependant deductions. Exclude rent covered by "
        "Housing Benefit and mortgage interest. Enter separately because "
        "housing_service_charges can include ineligible costs such as repairs."
    )
