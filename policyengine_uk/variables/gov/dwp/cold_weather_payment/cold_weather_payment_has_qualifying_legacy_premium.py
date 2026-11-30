from policyengine_uk.model_api import *


class cold_weather_payment_has_qualifying_legacy_premium(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    label = "Legacy award includes a Cold Weather Payment qualifying premium"
    documentation = (
        "Whether the claimant's legacy award includes a premium listed in "
        "the Cold Weather Payment regulations. The model reads its adult "
        "severe and enhanced disability premiums, and the ordinary "
        "disability premium for Income Support and income-based JSA. It "
        "estimates pensioner premiums from the claimant's or partner's age "
        "as applicable. Set this input to use the award's actual premiums, "
        "including any disabled-child premium. A carer premium alone "
        "cannot qualify."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2",
        "https://www.legislation.gov.uk/uksi/1996/207/schedule/1",
        "https://www.legislation.gov.uk/uksi/2008/794/schedule/4",
        "https://www.legislation.gov.uk/nisr/2010/344/regulation/2/made",
    )

    def formula(benunit, period, parameters):
        income_support = benunit("income_support", period) > 0
        jsa = benunit("claimant_or_partner_jsa_income", period) > 0
        esa = benunit("claimant_or_partner_esa_income", period) > 0
        person = benunit.members
        pensioner = person("is_claimant_or_partner", period) & person(
            "is_SP_age", period
        )
        pensioner_partner = pensioner & ~person("is_on_income_support", period)
        disability_premium = benunit("disability_premium", period) > 0
        enhanced_or_severe = (benunit("enhanced_disability_premium", period) > 0) | (
            benunit("severe_disability_premium", period) > 0
        )
        return (
            ((income_support | jsa | esa) & enhanced_or_severe)
            | ((income_support | jsa) & disability_premium)
            | (income_support & benunit.any(pensioner_partner))
            | ((jsa | esa) & benunit.any(pensioner))
        )
