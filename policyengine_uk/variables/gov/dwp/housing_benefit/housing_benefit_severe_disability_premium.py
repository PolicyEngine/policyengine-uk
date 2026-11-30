from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import replaces_definition
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_severe_disability_premium_applies import (
    housing_benefit_has_premium_blocker,
)
from policyengine_uk.variables.household.demographic.pension_age_severe_disability_premium import (
    pension_age_severe_disability_premium,
)
from policyengine_uk.variables.household.demographic.severe_disability_premium import (
    severe_disability_premium,
)


class housing_benefit_severe_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Severe disability premium in the Housing Benefit applicable amount"
    documentation = (
        "Annual severe disability premium under the working-age and "
        "pension-age Housing Benefit schedules. Applies the Housing Benefit "
        "residence test to the amount that follows from the qualifying "
        "benefits, partner and carer-benefit conditions. Reads an existing "
        "input or replacement definition for a legacy severe disability "
        "premium when supplied."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/14",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/paragraph/6",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/paragraph/14",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/4/paragraph/6",
    )

    def formula(benunit, period, parameters):
        legacy_override = replaces_definition(
            benunit, severe_disability_premium, period
        )
        pension_age_override = replaces_definition(
            benunit, pension_age_severe_disability_premium, period
        )
        if legacy_override:
            amount = benunit("severe_disability_premium", period)
        else:
            amount = benunit(
                "severe_disability_premium_before_non_dependant_test", period
            )
            qualifying = benunit.members(
                "receives_severe_disability_premium_qualifying_benefit", period
            )
            age_cutoff = parameters(
                period
            ).gov.dwp.disability_premia.severe_non_dependant_age
            blocked = housing_benefit_has_premium_blocker(
                benunit, period, qualifying, age_cutoff
            )
            amount = where(blocked, 0, amount)
        if legacy_override or pension_age_override:
            return where(
                benunit("housing_benefit_pension_age_regulations_apply", period),
                benunit("pension_age_severe_disability_premium", period),
                amount,
            )
        return amount
