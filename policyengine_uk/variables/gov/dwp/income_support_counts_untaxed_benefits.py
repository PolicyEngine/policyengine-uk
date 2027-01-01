from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


def has_untaxed_payment(benunit, period):
    person = benunit.members
    return benunit.any(
        person("is_claimant_or_partner", period)
        & (
            (person("iidb", period) > 0)
            | (person("sda_pre_overlap", period) > 0)
            | (person("maternity_allowance", period) > 0)
            | (person("afcs", period) > 0)
            | (person("war_widows_pension", period) > 0)
        )
    )


class income_support_counts_untaxed_benefits(Variable):
    value_type = bool
    entity = BenUnit
    label = "Income Support counts untaxed benefits for a Great Britain claimant"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/40",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9",
    )

    def formula(benunit, period, parameters):
        # The claimant must be under qualifying age. The partner need not be.
        person = benunit.members
        adult = person("is_claimant_or_partner", period)
        pensioner = person("has_attained_state_pension_credit_qualifying_age", period)
        has_claimant = benunit.any(adult & ~pensioner)
        country = benunit.household("country", period)
        # Gross IB alone cannot establish Schedule 2 paragraph 12(1)(a).
        # From 2015 the mixed-age pensioner rate wins for either term.
        mixed = (
            (period.start.year >= 2015) & has_claimant & benunit.any(adult & pensioner)
        )
        unknown_term = benunit.any(
            adult
            & (person("incapacity_benefit", period) > 0)
            & (person("incapacity_benefit_long_term", period) < 0)
        )
        return (
            has_untaxed_payment(benunit, period)
            & (
                ~unknown_term
                | mixed
                | benunit("income_support_qualifying_disability", period)
            )
            & has_claimant
            & (
                (country == Country.ENGLAND)
                | (country == Country.SCOTLAND)
                | (country == Country.WALES)
            )
        )
