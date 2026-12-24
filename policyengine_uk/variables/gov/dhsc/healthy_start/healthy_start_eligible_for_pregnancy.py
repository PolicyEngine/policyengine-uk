from policyengine_uk.model_api import *


class healthy_start_eligible_for_pregnancy(Variable):
    label = "Receives a qualifying benefit for Healthy Start in pregnancy"
    documentation = (
        "Whether the family's benefits qualify a pregnant adult for Healthy "
        "Start: any benefit that qualifies children, any Pension Credit, "
        "income-related Employment and Support Allowance, Income Support or "
        "income-based Jobseeker's Allowance. A person under 18 needs no "
        "qualifying benefit in pregnancy (see healthy_start_vouchers)."
    )
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/478/regulation/4",
    )

    def formula(benunit, period, parameters):
        if parameters(period).gov.dhsc.healthy_start.basic_rate == 0:
            return benunit.filled_array(False)
        return (
            benunit("healthy_start_eligible_for_children", period)
            | (benunit("pension_credit", period) > 0)
            | (benunit("income_support", period) > 0)
            | (benunit("claimant_or_partner_jsa_income", period) > 0)
            | (benunit("claimant_or_partner_esa_income", period) > 0)
        )
