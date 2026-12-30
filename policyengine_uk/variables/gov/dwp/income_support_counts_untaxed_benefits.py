from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


class income_support_counts_untaxed_benefits(Variable):
    value_type = bool
    entity = BenUnit
    label = "Income Support counts untaxed benefits as income"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/40",
        "https://www.legislation.gov.uk/nisr/1987/459/regulation/40",
        "https://www.legislation.gov.uk/nisr/1987/459/schedule/9",
    )

    def formula_2015(benunit, period, parameters):
        person = benunit.members
        adults = person("is_claimant_or_partner", period)
        pension_age = person("has_attained_state_pension_credit_qualifying_age", period)
        country = benunit.household("country", period)
        ordinary = benunit.any(
            adults
            & (
                (person("iidb", period) > 0)
                | (person("sda_pre_overlap", period) > 0)
                | (person("maternity_allowance", period) > 0)
            )
        )
        # Keep the NI war pension disregards and pension-age rules separate.
        pensioner = benunit.any(adults & pension_age)
        ni = (country == Country.NORTHERN_IRELAND) & ~pensioner
        war_payment = benunit.any(
            adults
            & (
                (person("afcs", period) > 0)
                | (person("war_widows_pension", period) > 0)
            )
        )
        # Gross IB alone cannot establish Schedule 2 paragraph 12(1)(a).
        unknown_term = benunit.any(
            person("is_claimant_or_partner", period)
            & (person("incapacity_benefit", period) > 0)
            & (person("incapacity_benefit_long_term", period) < 0)
        )
        gb = (
            (country == Country.ENGLAND)
            | (country == Country.SCOTLAND)
            | (country == Country.WALES)
        )
        known = ~unknown_term | benunit("income_support_qualifying_disability", period)
        return (ni & ordinary) | (
            gb
            & (ordinary | war_payment)
            & (known | pensioner)
            & (~pensioner | benunit.any(adults & ~pension_age))
        )


def gb_benefit_rules(benunit, period):
    """The GB Schedule 8 and 9 disregards only accompany the GB income test."""
    return benunit("income_support_counts_untaxed_benefits", period) & (
        benunit.household("country", period) != Country.NORTHERN_IRELAND
    )
