from policyengine_uk.model_api import *
from policyengine_uk.utils.carried_interest import assessed_without_carried_interest
from policyengine_uk.variables.gov.dwp.income_support_counts_untaxed_benefits import (
    counts_sda_and_iidb,
)
from policyengine_uk.variables.gov.dwp.income_support_net_earnings import (
    income_support_member_earnings,
)


class income_support_earnings_disregard(Variable):
    value_type = float
    entity = BenUnit
    label = "Income Support earnings disregard"
    documentation = (
        "Earnings disregarded in the Income Support means test under Schedule "
        "8 to the Income Support (General) Regulations 1987: £20 a week for a "
        "lone parent (paragraph 5), £10 for a couple (paragraph 6) and £5 "
        "otherwise (paragraph 9). Regulations 36(2) and 38(2) take these sums "
        "from net earnings, so the disregard is capped at the claimant's and "
        "partner's net earnings (income_support_net_earnings) and never "
        "reduces statutory pay, pensions, benefits or other income. A couple "
        "share one £10 (paragraph 6(a)). Where the means test counts SDA or "
        "IIDB, or another newly counted benefit in Great Britain, "
        "paragraph 4 allows £20 for a family with a "
        "disability premium. Otherwise carers share up to £20 including "
        "up to £5 from a non-carer partner (paragraphs 6A and 6B). "
        "Unmodelled disregards include listed part-time occupations (paragraphs 7 and 8), "
        "and the full disregards for past employment under paragraphs 1 to 3."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/8",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/36",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/38",
    )

    def formula(benunit, period, parameters):
        without = assessed_without_carried_interest(
            benunit, period, "income_support_earnings_disregard"
        )
        if without is not None:
            return without
        mt = parameters(period).gov.dwp.income_support.means_test
        counts = counts_sda_and_iidb(benunit, period)
        # Schedule 8 paras 5, 6 and 9 use mutually exclusive claimant types.
        weekly = (
            benunit("is_single_person", period) * mt.income_disregard_single
            + benunit("is_couple", period) * mt.income_disregard_couple
            + benunit("is_lone_parent", period) * mt.income_disregard_lone_parent
        )
        # Schedule 8 para 4 is independent of the Schedule 9 family cap.
        # Preserve the previous treatment outside the affected families.
        weekly = where(
            counts & (benunit("income_support_disability_premium", period) > 0),
            mt.income_disregard_disability,
            weekly,
        )
        ordinary = min_(
            weekly * WEEKS_IN_YEAR, benunit("income_support_net_earnings", period)
        )
        # Paras 6(b), 6A and 6B: one ceiling, with the couple minimum.
        applies = (
            counts
            & (benunit("carer_premium", period) > 0)
            & (benunit("income_support_disability_premium", period) == 0)
            & ~benunit("is_lone_parent", period)
        )
        if not applies.any():
            return ordinary
        earnings = income_support_member_earnings(benunit, period, parameters)
        carer = benunit.members("is_entitled_to_carer_benefit", period)
        own = benunit.sum(earnings * carer)
        partner = benunit.sum(earnings * ~carer)
        combined = own + min_(partner, mt.income_disregard_single * WEEKS_IN_YEAR)
        allowed = min_(combined, mt.income_disregard_carer * WEEKS_IN_YEAR)
        return where(applies, max_(ordinary, allowed), ordinary)
