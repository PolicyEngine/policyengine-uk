from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.uc_non_dependant_claim import (
    sum_by_claim,
)


class uc_non_dep_deductions(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit non-dependent deductions"
    documentation = (
        "Each non-dependant contributes in one claim (uc_non_dependant_claim). "
        "The exemption for a renter or joint renter applies in that claim."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/13",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/15",
    )

    def formula(benunit, period, parameters):
        deductions = benunit.members("uc_individual_non_dep_deduction", period)
        total = sum_by_claim(benunit, period, deductions)
        return where(benunit("uc_non_dep_deductions_renter_exempt", period), 0, total)
