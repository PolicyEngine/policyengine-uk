from policyengine_uk.model_api import *


def meets_legacy_disability_premium_condition(person, period):
    """Identify the member whose disability qualifies the family for the premium."""
    return (
        person("is_disabled_for_benefits", period)
        | (person("adult_disability_payment", period) > 0)
        | (person("child_disability_payment", period) > 0)
    )


class num_disabled_claimants_or_partners_for_legacy_benefits(Variable):
    value_type = int
    entity = BenUnit
    label = "Disabled claimants or partners for legacy benefits"
    documentation = (
        "Claimants and partners satisfying the model's disability indicator "
        "or receiving Adult Disability Payment or Child Disability Payment. "
        "The count is restricted to claimants and partners."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2/paragraph/11",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2022/177/contents",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        return benunit.sum(
            person("is_claimant_or_partner", period)
            & meets_legacy_disability_premium_condition(person, period)
        )
