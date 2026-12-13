from policyengine_uk.model_api import *
from policyengine_uk.variables.household.income._householder_rent import (
    rent_after_householder_liability_test,
)


class housing_benefit_eligible_rent(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Gross rent meeting the householder liability conditions"
    documentation = (
        "Family gross rent before caps and ineligible charges, excluding rent "
        "owed to a resident close relative or under a known noncommercial "
        "agreement. A joint tenant retains their separate share of the household "
        "rent. UNKNOWN relationship and agreement facts retain the existing "
        "assumptions. Gross personal and family expense inputs remain recorded; "
        "supply this variable to override the eligible amount directly."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/9",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/9",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/9",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/9",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/2/paragraph/5",
    )

    def formula(benunit, period, parameters):
        return rent_after_householder_liability_test(benunit, period)
