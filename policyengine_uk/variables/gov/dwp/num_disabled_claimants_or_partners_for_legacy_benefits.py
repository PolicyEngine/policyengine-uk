from policyengine_uk.model_api import *


def meets_wtc_disability_condition(person, period):
    """Use the existing disability proxy or an individual regulation 9 Case C award."""
    return (
        person("is_disabled_for_benefits", period)
        | (person("pip", period) > 0)
        | (person("dla", period) > 0)
        | (person("attendance_allowance", period) > 0)
        | (person("armed_forces_independence_payment", period) > 0)
        | (person("adult_disability_payment", period) > 0)
        | (person("child_disability_payment", period) > 0)
    )


def meets_legacy_disability_premium_condition(person, period):
    """Use individual awards, never the family’s calculated tax credits."""
    return (
        meets_wtc_disability_condition(person, period)
        | (person("sda", period) > 0)
        | person("receives_other_disability_premium_benefit", period)
    )


class num_disabled_claimants_or_partners_for_legacy_benefits(Variable):
    value_type = int
    entity = BenUnit
    label = "Disabled claimants or partners for legacy benefits"
    documentation = (
        "Claimants and partners satisfying the model's disability indicator "
        "or receiving a qualifying disability benefit. "
        "The count is restricted to claimants and partners below Pension Credit age."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2/paragraph/11",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/13",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2/paragraph/12",
        "https://www.legislation.gov.uk/uksi/1996/207/schedule/1/paragraph/14",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/12",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/paragraph/10",
        "https://www.legislation.gov.uk/uksi/2022/177/contents",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        return benunit.sum(
            person("is_claimant_or_partner", period)
            & ~person("has_attained_state_pension_credit_qualifying_age", period)
            & meets_legacy_disability_premium_condition(person, period)
        )
