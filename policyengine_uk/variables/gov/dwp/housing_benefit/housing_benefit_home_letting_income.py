from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.legacy_benefits_home_letting_income import (
    home_letting_income,
    pays_disregarded_rent_to_head,
)


class housing_benefit_home_letting_income(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Home-letting income counted for Housing Benefit"
    documentation = (
        "Legacy home-letting income, excluding payments from non-dependants "
        "under the working-age regulations. Pension-age regulations retain "
        "their board and lodging income rules. Supplied legacy income amounts "
        "remain authoritative apart from this newly applicable disregard."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/21",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/29",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        counted = person("is_claimant_or_partner", period)
        pension_age = benunit.any(person("is_SP_age", period) & counted)
        pension_rules = benunit("housing_benefit_pension_age_regulations_apply", period)
        before = home_letting_income(benunit, period, parameters, counted, pension_age)
        after = home_letting_income(
            benunit,
            period,
            parameters,
            counted,
            pension_age,
            disregard_non_dependants=pays_disregarded_rent_to_head(
                benunit, period, housing_benefit=True
            ),
        )
        disregard = where(pension_rules, 0, before - after)
        legacy = benunit("legacy_benefits_home_letting_income", period)
        return where(disregard > 0, max_(0, legacy - disregard), legacy)
