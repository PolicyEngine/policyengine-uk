from policyengine_uk.model_api import *
from policyengine_uk.variables.household.income._householder_rent import (
    householder_housing_claim_allowed,
    uc_disallowed_householder_rent,
)


class uc_householder_rent_is_allowed(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    label = "Householder rent passes the supplied liability facts"
    documentation = (
        "Whether known resident-close-relative or noncommercial agreement facts "
        "leave any eligible rent. UC also considers the close-relative fact of "
        "a child or qualifying young person the claimant or partner is "
        "responsible for, including PARENT. UNKNOWN retains the existing assumptions. "
        "This tests only those supplied facts, not every UC liability condition."
    )
    reference = (
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/26",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/2/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/2/paragraph/5",
    )

    def formula(benunit, period, parameters):
        return householder_housing_claim_allowed(
            benunit,
            period,
            "uc_eligible_rent",
            barred=uc_disallowed_householder_rent(benunit.members, period),
        )
