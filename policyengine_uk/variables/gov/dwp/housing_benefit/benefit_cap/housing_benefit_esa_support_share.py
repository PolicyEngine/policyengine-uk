from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp._legacy_award_payee import (
    is_payee_of_couple_award,
)


class housing_benefit_esa_support_share(Variable):
    value_type = float
    entity = BenUnit
    label = "Share of the year ESA exempts Housing Benefit from the cap"
    documentation = (
        "Only the claimant's or partner's ESA with a support component counts. "
        "Contributory ESA continues after income-related ESA ends. For the "
        "latter, use the same payable share as the couple's award, including "
        "any appointee saving."
    )
    definition_period = YEAR
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75F",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73F",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        couple = person("is_claimant_or_partner", period)
        support = couple & person("esa_includes_support_component", period)
        continuing = benunit.any(support & (person("esa_contrib", period) > 0))
        payee = is_payee_of_couple_award(
            person,
            period,
            "esa_income_reported",
            can_claim=~person("is_SP_age", period),
        )
        qualifying = (benunit("claimant_or_partner_esa_income", period) > 0) & (
            benunit.any(support & payee)
        )
        share = benunit.max(
            where(couple, person("esa_income_payable_share", period), 0)
        )
        # A positive award held despite a zero statutory share overrides
        # closure. Only a part-year share identifies an end within the year.
        return where(continuing, 1, where(qualifying, where(share > 0, share, 1), 0))
