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
        "housing_service_charges can include ineligible costs such as repairs. "
        "Other families’ awards are checked without this addition to avoid a "
        "circular calculation. The model skips deductions already made for the "
        "same adult in calculated Housing Benefit. If the claimant or partner "
        "reports Housing Benefit, it assumes all deductions were made there. "
        "An adult child can count even in the claimant’s family or when paying "
        "rent to a close relative. In 2026–27, £250 weekly wages plus £192.22 Universal "
        "Credit and £44.95 Child Benefit give a £119.85 deduction instead of "
        "£46.85 for a full-time worker. A 24-year-old on Universal Credit with "
        "no earnings or a 75-year-old receiving Pension Credit is exempt from "
        "the £20.40 deduction."
    )
