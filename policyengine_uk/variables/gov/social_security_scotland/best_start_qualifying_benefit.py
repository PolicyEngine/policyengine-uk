from policyengine_uk.model_api import *


class best_start_qualifying_benefit(Variable):
    label = "Receives a qualifying benefit for Best Start Grant and Best Start Foods"
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2018/370/schedule/1",
        "https://www.legislation.gov.uk/ssi/2019/193/regulation/10",
    )

    def formula(benunit, period, parameters):
        return (
            (benunit("universal_credit", period) > 0)
            | (benunit("housing_benefit", period) > 0)
            | (benunit("pension_credit", period) > 0)
            | (benunit("income_support_for_annual_tests", period) > 0)
            | (benunit("claimant_or_partner_jsa_income", period) > 0)
            | (benunit("claimant_or_partner_esa_income", period) > 0)
            | (benunit("child_tax_credit", period) > 0)
            | (benunit("working_tax_credit", period) > 0)
        )
