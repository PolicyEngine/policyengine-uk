from policyengine_uk.model_api import *
from policyengine_uk.variables.household.income._householder_rent import (
    rent_after_householder_liability_test,
    uc_disallowed_householder_rent,
)


class uc_eligible_rent(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Gross rent meeting the householder liability conditions"
    documentation = (
        "Family gross rent before caps and ineligible charges, excluding rent "
        "owed to a resident close relative of the claimant, partner, or a "
        "child or qualifying young person they are responsible for (including "
        "a relationship recorded as PARENT), or under a "
        "known noncommercial agreement. A joint tenant retains their separate "
        "share of the household rent but cannot claim another adult's "
        "separate lodging bill. UNKNOWN facts retain the existing "
        "assumptions. Gross personal and family expense inputs remain recorded; "
        "supply this variable to override the eligible amount directly."
    )
    reference = (
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/26",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/2/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/24",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/2/paragraph/5",
    )

    def formula(benunit, period, parameters):
        return rent_after_householder_liability_test(
            benunit,
            period,
            barred=uc_disallowed_householder_rent(benunit.members, period),
        )
