from policyengine_uk.model_api import *
from policyengine_uk.utils.household_subset import (
    WHOLE_POPULATION,
    _drop,
    household_subset,
)
from policyengine_uk.utils.scottish_child_payment import annual_scottish_child_payment
from policyengine_uk.utils.uc_award_periods import (
    HALVES,
    QUARTERS_IN_YEAR,
    _branch_with,
    count_quarters_without,
    in_half,
    weeks_with_award,
)
from policyengine_uk.variables.gov.dwp.universal_credit.income.uc_income_reduction import (
    assessment_periods,
    tested_on_the_year,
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
# What else in the home a claim can lower.
ELSEWHERE = ["council_tax_benefit", "housing_benefit"]


def scottish_child_payment_from_a_claim(benunit, period, parameters):
    """A year's payment for the children whom an award would qualify."""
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
    return (
        benunit.sum(
            annual_scottish_child_payment(scp, person("age", period))
            * in_scotland
            * person("is_scp_eligible_child", period)
            * person("would_claim_scp", period)
        )
        * scp.qualifying_benefits.universal_credit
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
    scp_from_claim = scottish_child_payment_from_a_claim(benunit, period, parameters)
    person = benunit.members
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


def costs_the_home_more(benunit, period, parameters, can_choose, claims, declines):
    """Families that the year's own test leaves without a claim, as in other years,
    and whose claim for some months of 2021-22 would take more off the home's
    Council Tax Reduction and Housing Benefit than it brings over the top-up it
    ends. They keep the top-up all year.

    So does such a family with the carer element: its award would also end the
    severe disability addition or premium of the person cared for."""
    nobody = np.zeros(benunit.count, dtype=bool)
    top_up = add(benunit, period, ["tax_free_childcare_without_universal_credit"])
    award = tested_on_the_year(benunit, period, parameters)[1] * MONTHS_IN_YEAR
    scp = scottish_child_payment_from_a_claim(benunit, period, parameters)
    no_claim_by_the_year = (award <= 0) | (top_up > award + scp)
    asked = can_choose & ~declines & (top_up > 0) & no_claim_by_the_year
    if not asked.any():
        return nobody
    carer = benunit("uc_carer_element", period) > 0
    half = benunit("uc_half_year_forgone", period)
    whole, first, second = [brings - lost for brings, lost in claims]
    gain = where(half == 2, first, where(half == 1, second, whole))

    person = benunit.members
    people = person.household.any(benunit.project(asked & ~carer))
    if not people.any():
        return asked & carer
    head = person("is_benunit_head", period)
    # What a claim brings the home, and then what it changes in the others.
    brings = person.household.sum(head * benunit.project(asked * gain))
    with household_subset(benunit.simulation, "home_with_a_claim", people) as homes:
        kept = slice(None)
        if homes.person is not None:
            kept = getattr(homes.simulation, WHOLE_POPULATION)[1]["benunit"]
        for sign, forgoes in ((1, declines), (-1, declines | asked)):
            branch = _branch_with(
                homes.simulation,
                period,
                {
                    "forgoes_universal_credit_for_tax_free_childcare": forgoes[kept],
                    "uc_half_year_forgone": where(forgoes, 0, half)[kept],
                },
            )
            try:
                members = branch.populations["person"]
                paid = add(members.benunit, period, ELSEWHERE)
                total = members.household.sum(homes.take(head) * paid)
                brings = brings + sign * homes.expand(total)
            finally:
                _drop([(homes.simulation, branch.branch_name)])
    return asked & (carer | (benunit.min(brings) < -0.005))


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
        "(uc_half_year_forgone). A family that the year's own test leaves without "
        "a claim still makes none if one for some months would take more off the "
        "home's Council Tax Reduction and Housing Benefit than it brings, or if it "
        "would have the carer element (costs_the_home_more)."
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
        declines = can_choose & np.logical_and.reduce(
            [top_up > brings for brings, top_up in claims]
        )
        if len(claims) == 1:
            return declines
        return declines | costs_the_home_more(
            benunit, period, parameters, can_choose, claims, declines
        )
