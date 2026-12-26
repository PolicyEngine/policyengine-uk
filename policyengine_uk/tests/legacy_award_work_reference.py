"""Reference readings of the income-related ESA and income-based JSA screens.

Written from the law, family by family and in plain Python, for property
tests to compare with the model (test_legacy_award_work_properties.py and
test_income_support_eligibility_properties.py). Each adult is a dict of
simulation inputs for one year: hours_worked (annual), employment_income,
self_employment_income, employee_pension_contributions,
personal_pension_contributions, statutory_sick_pay, statutory_maternity_pay,
statutory_paternity_pay, receives_carer_benefit, care_hours, age and the
reported awards.

- Capital (WRA 2007 Sch 1 para 6(1)(b), ESA Regs reg 110; JSA 1995 s.13(1),
  JSA Regs reg 107): within £16,000, with £1 a week of tariff income for
  each £250 or part over £6,000.
- ESA claimant (para 6(1)(e), ESA Regs reg 41(1)): paid work is remunerative
  unless it is exempt work: earnings of no more than £20 a week (reg 45(2)),
  or under 16 hours with earnings within the higher limit (reg 45(4)).
  Pay is net of PAYE and primary Class 1 on the pay alone and half the
  pension contributions (reg 96(3)). Statutory sick, maternity and
  paternity pay are not earnings (reg 95(2)(b)): they are ignored, and no
  tax or Class 1 on them comes off the pay. Self-employment is the profit
  less a notional basic-rate tax on the profit above the personal allowance,
  notional main-rate Class 4 (and Class 2 before 6 April 2024) and half the
  personal pension contributions (reg 98(3), reg 99); a loss is not set
  against pay (reg 98(11)).
- ESA partner (para 6(1)(f), reg 42(1)): 24 hours or more, unless a carer
  (reg 43(2)(c)).
- ESA age (WRA 2007 s.1(3)(c)): no claimant may have reached pensionable age,
  their own State Pension age (s.1(6); Pensions Act 1995 Sch 4 para 1). A
  caller that reads the model's pensionable age passes it as is_SP_age;
  otherwise ages avoid 65 to 69. In the years tested (2025 and 2026) anyone
  aged 64 or under was born after 5 October 1960, reaches pensionable age at
  66 or later, and so falls below it; anyone aged 70 or over was born before
  6 April 1960 and reached it at 66 or earlier.
- ESA and State Pension Credit (para 6(1)(c) and (d)): neither the claimant
  nor the other member of the couple may be entitled to it. A caller that
  knows passes whether the couple is entitled (on_pension_credit): it would
  claim, and it would get Pension Credit with no income-related ESA in the
  family. Otherwise no member reports Pension Credit or Housing Benefit, so
  no mixed-age couple keeps the SI 2019/37 art 4 saving and the
  exclusion of mixed-age couples is in force (SPCA 2002 s.4(1A)). Only a
  couple every member of which has reached the qualifying age can then be
  entitled, and from 2019-20 that is pensionable age for everyone (SPCA 2002
  s.1(6)), so each of them has reached pensionable age and has no claim
  under s.1(3)(c), whether or not DWP pays the couple Pension Credit. A
  member outside the couple keeps their own claim even when the couple has
  an entitlement to Pension Credit.
- JSA claimant (s.1(2)(e), reg 51(1)(a)): 16 hours or more, with no
  exception for carers doing unrelated paid work. The other member of the
  couple: 24 hours or more (s.3(1)(e), reg 51(1)(b)). In a joint-claim
  couple each member is a claimant at 16 hours (s.1(2B)(b)), but a member
  may claim alone when the other works 16 to under 24 hours (reg 3E(1),
  (2)(g)), so the limit is 24 either way.
- The claimant is a member who reports the award; when the claimant or
  partner reports one, only they are candidates.
- Reports whose own award is closed are excluded before selecting claimants.
  The existing annual proxy is read separately for the couple and for each
  other adult; it is not a notice or deadline simulation.
"""

import math

WEEKS = 52


def tariff_income(capital, rules):
    """Annual tariff income: £1 a week for each £250 (or part) over £6,000."""
    excess = max(0, capital - rules.tariff_income.threshold)
    return (
        math.ceil(excess / rules.tariff_income.step)
        * rules.tariff_income.amount
        * WEEKS
    )


def award_survives_capital_test(reported, capital, rules):
    """Whether a reported award survives a legacy benefit's capital test."""
    return (
        reported > 0
        and capital <= rules.limit
        and reported > tariff_income(capital, rules)
    )


def carer(adult):
    return (
        adult.get("receives_carer_benefit", False) or adult.get("care_hours", 0) >= 35
    )


def weekly_hours(adult):
    return adult.get("hours_worked", 0) / WEEKS


def esa_weekly_earnings(adult, parameters):
    """Net weekly earnings for the exempt work limits. Covers pay within the
    basic rate band, a self-employment profit within the Class 4 upper limit
    or a loss, any mix of the two, and no other income, for someone in
    England; National Insurance stops at state pension age (66 in the years
    tested)."""
    hmrc = parameters.gov.hmrc
    allowance = hmrc.income_tax.allowances.personal_allowance.amount
    basic_rate = hmrc.income_tax.rates.uk.rates[0]
    ni_liable = adult["age"] < 66
    pay = adult.get("employment_income", 0)
    profit = max(0, adult.get("self_employment_income", 0))
    employee_pension = adult.get("employee_pension_contributions", 0)
    personal_pension = adult.get("personal_pension_contributions", 0)
    pension_from_profit = personal_pension if profit > 0 else 0
    pension_from_pay = employee_pension + personal_pension - pension_from_profit
    assert pay <= hmrc.income_tax.rates.uk.thresholds[1] + allowance, adult
    # Reg 96(3): PAYE on the pay alone, with employee contributions taken off
    # taxable pay (net pay arrangements).
    tax_on_pay = basic_rate * max(0, pay - min(employee_pension, pay) - allowance)
    class_1 = hmrc.national_insurance.class_1
    threshold = class_1.employee_scale.components[1].threshold * WEEKS
    class_1_on_pay = (
        class_1.employee_scale.components[1].rate * max(0, pay - threshold)
        if ni_liable
        else 0
    )
    net_pay = max(0, pay - tax_on_pay - class_1_on_pay - pension_from_pay / 2)
    # Reg 99(1): basic rate on the profit less the personal allowance, whatever
    # relief pension contributions attract. Reg 99(3)(b): main-rate Class 4.
    # Reg 99(3)(a): Class 2, before 6 April 2024.
    notional_tax = basic_rate * max(0, profit - allowance)
    nics = hmrc.national_insurance
    class_4 = nics.class_4
    assert profit <= class_4.contribution_scale.components[2].threshold, adult
    notional_class_4 = (
        class_4.contribution_scale.components[1].rate
        * max(0, profit - class_4.contribution_scale.components[1].threshold)
        if ni_liable
        else 0
    )
    rule = parameters.gov.dwp.ESA.income.self_employment_class_2
    if rule.above_lower_profits_threshold:
        class_2_due = profit > nics.class_2.lower_profits_threshold
    else:
        class_2_due = profit >= nics.class_2.small_profits_threshold
    notional_class_2 = (
        nics.class_2.flat_rate * WEEKS
        if rule.deducted and class_2_due and ni_liable
        else 0
    )
    net_profit = max(
        0,
        profit
        - notional_tax
        - notional_class_4
        - notional_class_2
        - pension_from_profit / 2,
    )
    return (net_pay + net_profit) / WEEKS


def esa_higher_earnings_limit(parameters):
    """Reg 45(4) from 11 April 2011: 16 x the adult/NLW rate (reg 2(1),
    DMG 41190), with part of a pound under 50p rounded up to 50p and over
    50p up to the next pound (reg 45(9A))."""
    exempt_work = parameters.gov.dwp.ESA.exempt_work
    # The scale is sorted by age. The final band holds the designated adult
    # rate even if a reform sets a younger band's rate above it.
    adult_rate = parameters.gov.hmrc.minimum_wage.non_apprentice.amounts[-1]
    limit = exempt_work.higher_earnings_limit_minimum_wage_hours * adult_rate
    return math.ceil(round(limit * 2, 6)) / 2


def esa_claimant_in_remunerative_work(adult, parameters):
    exempt_work = parameters.gov.dwp.ESA.exempt_work
    earnings = esa_weekly_earnings(adult, parameters)
    within_lower_limit = earnings <= exempt_work.lower_earnings_limit
    permitted_work = weekly_hours(
        adult
    ) < exempt_work.hours_limit and earnings <= esa_higher_earnings_limit(parameters)
    return not (within_lower_limit or permitted_work)


def reached_pensionable_age(adult):
    """WRA 2007 s.1(3)(c): whether the adult has reached pensionable age."""
    if "is_SP_age" in adult:
        return bool(adult["is_SP_age"])
    assert not 65 <= adult["age"] < 70, adult
    return adult["age"] >= 70


def couple_on_pension_credit(couple):
    """Para 6(1)(c) and (d), for a couple with no Pension Credit or Housing
    Benefit reports in 2025 or 2026: a couple every member of which has
    reached the qualifying age, each of whom has also reached pensionable
    age and so has no claim under s.1(3)(c), whether or not DWP pays the
    couple Pension Credit."""
    assert not any(
        adult.get("pension_credit_reported", 0)
        or adult.get("housing_benefit_reported", 0)
        for adult in couple
    ), couple
    return len(couple) > 0 and all(reached_pensionable_age(a) for a in couple)


def legacy_benefits_closed(couple, others, parameters):
    """Annual closure proxy for the claimant's and partner's own award.

    Reports by other members neither close nor shield it (SI 2014/1230
    regs 44(1), (4) and 46(1)). This is the existing annual proxy, not a
    notice/deadline model. The generators draw tax-credit reports only in
    years with tax credits, in which they close nothing. Ages avoid the
    changing Pension Credit qualifying-age boundary.
    """
    dwp = parameters.gov.dwp
    members = couple + others
    assert dwp.tax_credits.active or not any(
        member.get("child_tax_credit_reported", 0)
        or member.get("working_tax_credit_reported", 0)
        for member in members
    ), "tax credit closures are not read here"

    def reports(variable):
        return any(member.get(variable, 0) > 0 for member in couple)

    closed_report = (
        reports("income_support_reported") and not dwp.income_support.active
    ) or (reports("jsa_income_reported") and not dwp.JSA.income.active)
    if not closed_report or reports("pension_credit_reported"):
        return False
    assert all(not 65 <= adult["age"] < 70 for adult in couple), couple
    return not all(adult["age"] >= 70 for adult in couple)


def esa_abolition_claim(couple, parameters):
    """Whether the claimant and partner claim Universal Credit when the
    abolition of income-related ESA reaches their award, which ends their
    reports (esa_income_report_closed).

    The abolition reaches every remaining award on 1 July 2026 in England
    (SI 2025/1148 art. 3A), the households' default country, so it reaches
    any award reported in a year with less than all of it payable. Where a
    member who reports the award has an appointee saving
    (esa_income_appointee_saving), DWP keeps the whole claim payable (art.
    3A(2)); like esa_income_payable_share, this function ignores a saving
    held only by a member who reports nothing.
    would_claim_uc_at_legacy_closure keeps its default, true. The conditions
    are those of the other working-age closures: no Pension Credit report,
    and not all pension age.
    """
    payable = parameters.gov.dwp.ESA.income.awards_payable.great_britain
    reporters = [m for m in couple if m.get("esa_income_reported", 0) > 0]
    saved = any(m.get("esa_income_appointee_saving", False) for m in reporters)
    on_pension_credit = any(m.get("pension_credit_reported", 0) > 0 for m in couple)
    if not reporters or saved or payable >= 1 or on_pension_credit:
        return False
    assert all(not 65 <= adult["age"] < 70 for adult in couple), couple
    return not all(adult["age"] >= 70 for adult in couple)


def couple_report_closed(couple, reported, parameters):
    """Whether the claimant's and partner's own reports of an award have
    closed: their legacy benefits have closed, or, for income-related ESA,
    they claim Universal Credit when its abolition reaches the award."""
    closed = legacy_benefits_closed(couple, [], parameters)
    if reported == "esa_income_reported":
        closed = closed or esa_abolition_claim(couple, parameters)
    return closed


def candidates(couple, others, reported, parameters):
    """Indexes (into couple + others) of members who could be the claimant."""
    members = couple + others
    couple_closed = couple_report_closed(couple, reported, parameters)
    open_reports = [
        member.get(reported, 0) > 0
        and not (
            couple_closed
            if i < len(couple)
            else legacy_benefits_closed([member], [], parameters)
        )
        for i, member in enumerate(members)
    ]
    couple_reports = any(open_reports[: len(couple)])
    return [
        i
        for i, reports in enumerate(open_reports)
        if reports and (i < len(couple) or not couple_reports)
    ]


def esa_screen(couple, others, capital, parameters, on_pension_credit=None):
    """esa_income_eligible for a claimant and partner (couple) and other
    members of the benefit unit outside the family (others). on_pension_credit
    is whether the couple is entitled to State Pension Credit, if the caller
    knows it."""
    ESA = parameters.gov.dwp.ESA.income
    members = couple + others

    def barred(i):
        # WRA 2007 s.1(3)(c), for every claimant.
        if reached_pensionable_age(members[i]):
            return True
        # Sch 1 para 6(1)(c) and (d), for the couple's claim only.
        if i >= len(couple):
            return False
        if on_pension_credit is not None:
            return bool(on_pension_credit)
        return couple_on_pension_credit(couple)

    def other_member_works(i):
        if i >= len(couple):
            return False
        return any(
            not carer(other)
            and weekly_hours(other) >= ESA.remunerative_work.partner_hours
            for j, other in enumerate(couple)
            if j != i
        )

    passes = any(
        not barred(i)
        and not esa_claimant_in_remunerative_work(members[i], parameters)
        and not other_member_works(i)
        for i in candidates(couple, others, "esa_income_reported", parameters)
    )
    return passes and capital <= ESA.capital.limit


def jsa_screen(couple, others, capital, parameters):
    """jsa_income_eligible for a claimant and partner (couple) and other
    members of the benefit unit outside the family (others)."""
    JSA = parameters.gov.dwp.JSA
    WORK = JSA.remunerative_work
    members = couple + others
    other_limit = WORK.partner_hours

    def other_member_works(i):
        if i >= len(couple):
            return False
        return any(
            weekly_hours(other) >= other_limit
            for j, other in enumerate(couple)
            if j != i
        )

    passes = any(
        weekly_hours(members[i]) < WORK.claimant_hours and not other_member_works(i)
        for i in candidates(couple, others, "jsa_income_reported", parameters)
    )
    return passes and capital <= JSA.income.capital.limit
