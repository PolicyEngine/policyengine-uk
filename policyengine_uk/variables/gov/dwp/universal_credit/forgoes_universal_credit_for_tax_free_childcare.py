from policyengine_uk.model_api import *
from policyengine_uk.utils.scottish_child_payment import annual_scottish_child_payment
from policyengine_uk.utils.uc_award_periods import (
    HALVES,
    QUARTERS_IN_YEAR,
    count_quarters_without,
    in_half,
    weeks_with_award,
)
from policyengine_uk.variables.gov.dwp.universal_credit.income.uc_income_reduction import (
    assessment_periods,
)
from policyengine_uk.variables.gov.hmrc.tax_free_childcare._top_up import (
    UNIVERSAL_CREDIT_AWARDS,
)

# Legacy awards a Universal Credit claim ends (SI 2014/1230 regs 8 and 46).
# A family receiving one, until DWP closes it, keeps today's claim: not
# claiming would keep that award as well as Tax-Free Childcare, which this
# comparison does not weigh. Income-related ESA counts only while some of
# the year is payable (esa_income_payable_share): its abolition ends the
# award whether or not the family claims (SI 2025/1148 art. 3A).
LEGACY_AWARDS = (
    "child_tax_credit_reported",
    "working_tax_credit_reported",
    "housing_benefit_reported",
    "income_support_reported",
    "jsa_income_reported",
)


def what_each_claim_is_worth(benunit, period, parameters):
    """Whether the family could take Tax-Free Childcare instead of Universal
    Credit, and what each claim it could make brings and costs:
    ``(can_choose, [(award and Scottish Child Payment, top-up lost), ...])``.

    The first claim is for the whole year. In 2021-22, whose award is worked
    out by assessment period, one for each of HALVES follows. None where
    Universal Credit no longer ends Tax-Free Childcare."""
    p = parameters(period).gov.hmrc.tax_free_childcare
    if not any(
        program in UNIVERSAL_CREDIT_AWARDS for program in p.disqualifying_benefits
    ):
        return None
    award = benunit("uc_maximum_amount", period) - benunit(
        "uc_income_reduction", period
    )
    # Any award qualifies the family for Scottish Child Payment
    # (is_scp_eligible). A family that could forgo has no other
    # qualifying benefit: the rest are legacy awards, which keep the
    # claim, or Pension Credit, which rules Universal Credit out. So the
    # claim brings the family's whole payment. It is built from the
    # payment's own conditions, since scottish_child_payment reads
    # universal_credit.
    scp = parameters(period).gov.social_security_scotland.scottish_child_payment
    person = benunit.members
    in_scotland = person.household("country", period).decode_to_str() == "SCOTLAND"
    scp_from_claim = (
        benunit.sum(
            annual_scottish_child_payment(scp, person("age", period))
            * in_scotland
            * person("is_scp_eligible_child", period)
            * person("would_claim_scp", period)
        )
        * scp.qualifying_benefits.universal_credit
    )
    top_up = add(benunit, period, ["tax_free_childcare_without_universal_credit"])
    esa_payable = person("esa_income_payable_share", period) > 0
    esa_award = benunit.sum(person("esa_income_reported", period) * esa_payable)
    legacy = (add(benunit, period, LEGACY_AWARDS) > 0) | (esa_award > 0)
    keeps_no_legacy_award = ~legacy | benunit("legacy_benefits_closed", period)
    can_choose = keeps_no_legacy_award & (award > 0)
    periods = assessment_periods(benunit, period, parameters)
    if periods is None:
        return can_choose, [(award + scp_from_claim, top_up)]
    # An award for some months of the year brings the payment for those weeks
    # only, and ends Tax-Free Childcare in those quarters only.
    claims = []
    for half in (None, *HALVES):
        amounts = [
            amount * (half is None or in_half(number, half))
            for number, (_, amount) in enumerate(periods)
        ]
        awarded = [amount > 0 for amount in amounts]
        weeks = weeks_with_award(awarded, period.start.year)
        lost = QUARTERS_IN_YEAR - count_quarters_without(awarded)
        claims.append(
            (
                sum(amounts) / 100 + scp_from_claim * weeks / WEEKS_IN_YEAR,
                top_up * lost / QUARTERS_IN_YEAR,
            )
        )
    return can_choose, claims


class forgoes_universal_credit_for_tax_free_childcare(Variable):
    value_type = bool
    entity = BenUnit
    label = "Forgoes Universal Credit for Tax-Free Childcare"
    documentation = (
        "Whether a family that would claim Universal Credit takes Tax-Free "
        "Childcare instead, because the top-up it would get "
        "(tax_free_childcare_without_universal_credit) is worth more than "
        "what the claim brings: its award before the benefit cap and "
        "deductions, and in Scotland the Scottish Child Payment the award "
        "qualifies its children for. Universal Credit is paid only on a "
        "claim, and any award ends Tax-Free Childcare, so a family better "
        "off with the top-up does not claim. The award is taken before "
        "deductions, which repay debts the family owes either way, and "
        "before the benefit cap, which spares the earnings the Tax-Free "
        "Childcare work condition requires. A family with a legacy award a "
        "claim would end keeps its claim. A family that forgoes the award "
        "gets none (universal_credit_pre_benefit_cap); "
        "claims_universal_credit, which other rules read, is unchanged. In "
        "2021-22 an award for some months of the year is weighed against the "
        "top-up for the quarters it touches, with the Scottish Child Payment "
        "for its own weeks, and a family can forgo one half of the year only "
        "(uc_half_year_forgone)."
    )
    definition_period = YEAR
    defined_for = "claims_universal_credit"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/5/section/1",
        "https://www.legislation.gov.uk/ukpga/2014/28/section/11",
    )

    def formula(benunit, period, parameters):
        found = what_each_claim_is_worth(benunit, period, parameters)
        if found is None:
            return np.zeros(benunit.count, dtype=bool)
        can_choose, claims = found
        return can_choose & np.logical_and.reduce(
            [top_up > brings for brings, top_up in claims]
        )
