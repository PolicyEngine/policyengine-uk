from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


class cold_weather_payment_eligible(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    label = "Eligible for Cold Weather Payment"
    documentation = (
        "Whether a benefit unit in England, Wales or Northern Ireland meets "
        "the benefit, work and accommodation conditions for Cold Weather "
        "Payment. The model uses annual circumstances from 2023 and applies "
        "them to every supplied spell. It assesses one claim per benefit unit."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/1988/1724/regulation/1A",
        "https://www.legislation.gov.uk/nisr/2010/344/regulation/2/made",
        "https://www.legislation.gov.uk/nisr/2017/116/regulation/3/made",
        "https://www.legislation.gov.uk/nisr/2017/146/schedule/1/paragraph/2/made",
    )

    def formula_2023(benunit, period, parameters):
        country = benunit.household("country", period)
        covered = (
            (country == Country.ENGLAND)
            | (country == Country.WALES)
            | (country == Country.NORTHERN_IRELAND)
        )

        young_child = benunit("youngest_child_age_for_legacy_benefits", period) < 5
        disabled_child_tax_credit = (benunit("child_tax_credit", period) > 0) & (
            (benunit("CTC_disabled_child_element", period) > 0)
            | (benunit("CTC_severely_disabled_child_element", period) > 0)
        )
        child_condition = young_child | disabled_child_tax_credit
        accommodation_allowed = (
            ~benunit("cold_weather_payment_in_excluded_accommodation", period)
            | child_condition
        )

        person = benunit.members
        uc_claimant = person("is_uc_single_or_joint_claimant", period)
        uc_paid_work = benunit.any(
            uc_claimant & person("cold_weather_payment_in_paid_work", period)
        )
        uc_limited_capability = benunit.any(
            uc_claimant
            & (
                person("uc_limited_capability_for_work", period)
                | person("uc_limited_capability_for_WRA", period)
            )
        )
        uc_disabled_child = benunit.any(
            (person("uc_individual_disabled_child_element", period) > 0)
            | (person("uc_individual_severely_disabled_child_element", period) > 0)
        )
        uc_qualifies = (benunit("universal_credit", period) > 0) & (
            uc_disabled_child
            | (~uc_paid_work & (uc_limited_capability | child_condition))
        )

        esa_group = benunit.any(
            person("is_claimant_or_partner", period)
            & person("is_on_income_related_esa", period)
            & person("cold_weather_payment_esa_in_qualifying_group", period)
        )
        legacy_qualifies = benunit(
            "in_receipt_of_income_support_jsa_ib_or_esa_ir", period
        ) & (
            child_condition
            | benunit("cold_weather_payment_has_qualifying_legacy_premium", period)
            | esa_group
        )
        pension_credit = benunit("pension_credit", period) > 0
        return (
            covered
            & accommodation_allowed
            & (pension_credit | uc_qualifies | legacy_qualifies)
        )
