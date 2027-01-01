from policyengine_uk.model_api import *
from policyengine_uk.utils.ni_awards import new_means_tested_claim
from policyengine_uk.variables.household.demographic.country import Country


class income_support_counts_untaxed_benefits(Variable):
    value_type = bool
    entity = BenUnit
    label = "Income Support counts untaxed working-age benefits"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2"

    def formula(benunit, period, parameters):
        # Retain the previous means test for mixed-age couples until the
        # Schedule 2 pensioner premiums are modelled alongside the income.
        person = benunit.members
        pensioner = benunit.any(
            person("is_claimant_or_partner", period)
            & person("has_attained_state_pension_credit_qualifying_age", period)
        )
        country = benunit.household("country", period)
        has_payment = benunit.any(
            person("is_claimant_or_partner", period)
            & (
                (person("iidb", period) > 0)
                | (person("sda_pre_overlap", period) > 0)
                | (person("maternity_allowance", period) > 0)
                | (person("afcs", period) > 0)
                | (person("war_widows_pension", period) > 0)
            )
        )
        # Gross IB alone cannot establish Schedule 2 paragraph 12(1)(a).
        unknown_term = benunit.any(
            person("is_claimant_or_partner", period)
            & (person("incapacity_benefit", period) > 0)
            & (person("incapacity_benefit_long_term", period) < 0)
        )
        if 2015 <= period.start.year <= 2017 and has_payment.any():
            new = new_means_tested_claim(benunit, period)
        else:
            new = benunit.filled_array(False)
        return (new & has_payment) | (
            has_payment
            & (~unknown_term | benunit("income_support_qualifying_disability", period))
            & ~pensioner
            & (
                (country == Country.ENGLAND)
                | (country == Country.SCOTLAND)
                | (country == Country.WALES)
            )
        )
