from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.income_support_counts_untaxed_benefits import (
    gb_benefit_rules,
)


class income_support_pensioner_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Income Support pensioner premium"
    documentation = (
        "Modelled for mixed-age couples in Great Britain with benefits in "
        "the untaxed income test. The three rates in Schedule 2 are equal."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2"

    def formula_2015(benunit, period, parameters):
        person = benunit.members
        adults = person("is_claimant_or_partner", period)
        older = person("has_attained_state_pension_credit_qualifying_age", period)
        mixed = benunit.any(adults & older) & benunit.any(adults & ~older)
        amounts = parameters(period).gov.dwp.income_support.amounts
        return where(
            mixed & gb_benefit_rules(benunit, period),
            amounts.couple_pensioner_premium * WEEKS_IN_YEAR,
            0,
        )
