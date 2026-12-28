"""Who is "on" a legacy income-related award."""

from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import (
    CLAIMANT_OR_PARTNER_AWARDS,
    HALF_PENNY,
    REPORT_CLOSED,
)
from policyengine_uk.variables.gov.dwp.esa_income import (
    income_related_esa_award_on_reports,
)

# The award each formula gives on open person reports, for an award with
# closures of its own beyond the legacy closure (REPORT_CLOSED).
AWARD_ON_REPORTS = {"esa_income": income_related_esa_award_on_reports}


def is_payee_of_couple_award(
    person, period, reported, can_claim=None, couple=None, entered_holder=None
):
    """Whether the claimant's or partner's family award is payable to this
    person. A person is on income-based JSA or income-related ESA on a day
    the allowance "is payable to him" (HB Regs 2006 reg 2(3) and (3A)); a
    person on Income Support is one "in receipt of" it (reg 2(1)). A couple's
    award is paid to the claimant, not the partner. The payee is the
    claimant or partner who reports the award, or the claimant where neither
    does (an award entered directly). Another member's report never moves
    the payee.

    can_claim, if given, limits the payee to the members of the couple who
    can be the claimant (for Pension Credit, those who have attained the
    qualifying age; for income-related ESA, those who have not reached
    pensionable age). Where neither can, both are considered, so a positive
    award entered for the couple is still paid to one of them.

    couple, if given (a person-level mask), replaces the claimant and
    partner (is_claimant_or_partner) where a rule reads another couple, such
    as the benefit cap's (benefit_cap_couple).

    entered_holder, if given (a person-level mask), names the claimant of an
    award that neither member reports, in place of the head or the elder: for
    income-related ESA, holds_entered_esa_award. It gives way where can_claim
    rules that person out."""
    claimant_or_partner = (
        person("is_claimant_or_partner", period) if couple is None else couple
    )
    reported_award = person(reported, period) > 0
    members = claimant_or_partner
    if can_claim is not None:
        able = members & can_claim
        claimant_or_partner = where(person.benunit.any(able), able, members)
    if reported in ("esa_income_reported", "jsa_income_reported"):
        entered = ~person.benunit.any(members & reported_award)
        eligible = eligible_payees(person, period, members, reported, entered)
        claimant_or_partner = where(
            person.benunit.any(eligible), eligible, claimant_or_partner
        )
    if entered_holder is not None:
        claimant_or_partner = prefer(person, claimant_or_partner, entered_holder)
    reports = reported_award & claimant_or_partner
    head = claimant_or_partner & person("is_benunit_head", period)
    eldest = claimant_or_partner & (
        person.get_rank(
            person.benunit, -person("age", period), condition=claimant_or_partner
        )
        == 0
    )
    claimant = where(person.benunit.any(head), head, eldest)
    return where(person.benunit.any(reports), reports, claimant)


def eligible_payees(person, period, members, reported, entered):
    """Candidates for ESA or an entered JSA award, before the usual
    report, head and age order. An empty set keeps the original choice."""
    dwp = person.simulation.tax_benefit_system.parameters(period).gov.dwp
    esa = reported == "esa_income_reported"
    if esa:
        # WRA 2007 s.1(3)(c), Sch 1 para 6(1)(e)-(f), including permitted work.
        barred = person("is_SP_age", period) | person(
            "esa_income_claimant_remunerative_work", period
        )
        partner_works = ~person("is_carer_for_benefits", period) & (
            person("esa_income_remunerative_work_hours", period)
            >= dwp.ESA.income.remunerative_work.partner_hours
        )
    else:
        # Jobseekers Act 1995 ss 1(2)(e), 3(1)(e), JSA Regs 1996 reg 51.
        hours = person("jsa_remunerative_work_hours", period)
        barred = hours >= dwp.JSA.remunerative_work.claimant_hours
        partner_works = hours >= dwp.JSA.remunerative_work.partner_hours
    partner_works &= members
    other_works = person.benunit.sum(partner_works) > partner_works
    eligible = members & ~barred & ~other_works
    return eligible if esa else eligible & entered


def own_report_is_paid(person, period, award, barred, capital_limit):
    """Whether income-related ESA or income-based JSA (award: "esa_income" or
    "jsa_income") is paid on this person's own report, for a member who is
    neither the claimant nor the partner and so claims in their own right.

    The model screens their claim on them alone. They must meet each
    condition of their own (barred is true where they fail one): they must
    not engage in remunerative work as its claimant, and, for income-related
    ESA, must not have reached pensionable age (Welfare Reform Act 2007
    s.1(3)(c)). The award on their report alone
    must be positive: the report exceeds the tariff income from the benefit
    unit's capital, within the capital limit (capital_limit). Their
    own capital is not observed, so the benefit unit's stands in for it.
    The benefit unit's screen (esa_income_eligible or jsa_income_eligible)
    cannot stand in for theirs, because when the claimant or partner reports
    an award it tests only them.

    Their own legacy benefits must remain open under the existing annual
    proxy (person_legacy_benefits_closed). A couple's closure does not end
    this separate claim. Income-related ESA also closes reports of its own
    (REPORT_CLOSED: its abolition, esa_income_report_closed). For it,
    own_report_is_paid compares the held award with the formula on open
    reports (AWARD_ON_REPORTS), both the benefit unit's award and the
    claimant's and partner's part of it (holds_formula_award). When both
    match, it applies the ESA report closure. When either differs, it
    applies only the person's legacy closure, and the benefit unit's held
    award decides payment. That award covers the whole unit, so an outside
    member with an open report stays paid while the unit's award stays
    positive, even if it leaves them nothing. The amounts can differ when a
    user enters esa_income, a reform replaces it, or
    disable_simulated_benefits holds both amounts in every year. The
    comparison can't separate two or more outside reporters in one benefit
    unit when the held total and the couple's part both equal the
    formula's: own_report_is_paid then applies each one's report
    closure. The benefit unit's award must also be in payment:
    positive, or nil while its work/capital screen fails and the award is not
    neutralised. A directly entered or reformed nil removes status while
    that screen passes; neutralising the award always removes it. These
    existing value-based override rules and shared-capital proxy are retained.
    """
    benunit = person.benunit
    own_award = (
        ~barred
        & (benunit(f"{award}_assessable_capital", period) <= capital_limit)
        & (
            person(f"{award}_reported", period)
            > benunit(f"{award}_tariff_income", period)
        )
    )
    closed = person("person_legacy_benefits_closed", period)
    if award in AWARD_ON_REPORTS:
        units = person.simulation.populations["benunit"]
        report_closed = person(REPORT_CLOSED[award], period)
        as_formula = holds_formula_award(units, period, award)
        closed = where(units.project(as_formula), report_closed, closed)
    removed = person.simulation.tax_benefit_system.get_variable(award).is_neutralized
    paid = benunit(award, period) > 0
    screen_fails = ~benunit(f"{award}_eligible", period)
    return own_award & ~closed & (paid | (screen_fails & (not removed)))


def holds_formula_award(benunit, period, award):
    """Whether each benefit unit holds its formula's award (award:
    "esa_income"): both the stored award and the claimant's and partner's
    part of it (claimant_or_partner_esa_income) equal the formula in
    AWARD_ON_REPORTS on open person reports, compared to within half a
    penny at the precision the model stores each in.

    benunit is the simulation's benefit-unit population. Under
    disable_simulated_benefits the two held amounts differ from the
    formula's split even where the held total equals the formula's: with
    £5,200 held for the family and £5,000 for the claimant and partner, an
    outside adult holds £200, whatever the claimant's own open report gives.

    When the model calculates both, they always match. esa_income applies
    the formula to open reports, and claimant_or_partner_award applies the
    same formula to the claimant's and partner's open reports. It sets that
    part to zero only where the part, or the stored total that bounds it,
    falls within half a penny of zero, so the formula's part then falls
    within half a penny of zero too.
    """
    award_on_reports = AWARD_ON_REPORTS[award]
    person = benunit.members
    open_reported = person(f"{award}_reported", period) * ~person(
        REPORT_CLOSED[award], period
    )
    couple = person("is_claimant_or_partner", period)
    held = (
        (benunit(award, period), award_on_reports(benunit, period, open_reported)),
        (
            benunit(CLAIMANT_OR_PARTNER_AWARDS[award], period),
            award_on_reports(benunit, period, open_reported, couple),
        ),
    )
    return np.logical_and.reduce(
        [
            np.isclose(stored, formula.astype(stored.dtype), rtol=0, atol=HALF_PENNY)
            for stored, formula in held
        ]
    )


def prefer(person, members, condition):
    """The members (a person-level mask) who meet the condition, or all of
    them in a benefit unit where none does."""
    preferred = members & condition
    return where(person.benunit.any(preferred), preferred, members)


def can_claim_couple_esa_award(person, period, couple):
    """Whether each person can be the claimant of the couple's income-related
    ESA under the tests in esa_income_eligible: they have not reached
    pensionable age and are not in remunerative work as its claimant, and
    their partner does not work 24 hours a week or more, unless the partner
    is a carer. couple is the person-level mask of the claimant and partner."""
    partner_hours = person.simulation.tax_benefit_system.parameters(
        period
    ).gov.dwp.ESA.income.remunerative_work.partner_hours
    works_as_partner = (
        couple
        & ~person("is_carer_for_benefits", period)
        & (person("esa_income_remunerative_work_hours", period) >= partner_hours)
    )
    partner_works = person.benunit.sum(works_as_partner) > works_as_partner
    return couple & ~(
        person("is_SP_age", period)
        | person("esa_income_claimant_remunerative_work", period)
        | partner_works
    )


def holds_entered_esa_award(person, period, couple=None):
    """Whether each person holds the couple's income-related ESA where neither
    member reports an award, so it was entered directly (esa_income or
    claimant_or_partner_esa_income). One member holds it:

    - one whose own award hasn't ended (esa_income_report_closed) before one
      whose award has;
    - then one who can be the claimant (can_claim_couple_esa_award) before one
      who cannot;
    - then the head of the benefit unit, or else the elder.

    Where a step fits neither member, it is left out. couple, if given,
    replaces the claimant and partner, as in is_payee_of_couple_award."""
    if couple is None:
        couple = person("is_claimant_or_partner", period)
    members = prefer(person, couple, ~person("esa_income_report_closed", period))
    members = prefer(
        person, members, can_claim_couple_esa_award(person, period, couple)
    )
    head_first = person("is_benunit_head", period) * 1_000 + person("age", period)
    return members & (
        person.get_rank(person.benunit, -head_first, condition=members) == 0
    )


def holds_couple_esa_award(benunit, period):
    """Whether each member is the person awarded the claimant's or partner's
    income-related ESA, for a rule that looks at that person's own group: the
    support group or the work-related activity group.

    A support component (esa_includes_support_component) can outlast the award
    it came with, so the other member's component doesn't count. The holder is
    the claimant or partner who reports the award. Where both report one:

    - a member whose own award has ended (esa_income_report_closed) gives way
      to one whose award hasn't;
    - then a member who cannot be the claimant gives way to one who can
      (can_claim_couple_esa_award);
    - if that leaves both, the reports don't say whose award it is, and both
      count.

    Where neither reports one (an award entered directly), the holder is the
    member that holds_entered_esa_award names, as in has_own_esa_award. Where
    the awards of both have ended, as a Universal Credit claim ends them, the
    closure can't say whose award it is and is left out: only a held award
    (entered directly, or kept by disable_simulated_benefits) is then
    positive, and the reports behind it name the holder. This names a person
    whether or not the award is positive: the caller tests the award.
    """
    person = benunit.members
    couple = person("is_claimant_or_partner", period)
    open_members = prefer(person, couple, ~person("esa_income_report_closed", period))
    reporters = open_members & (person("esa_income_reported", period) > 0)
    return where(
        benunit.project(benunit.any(reporters)),
        prefer(person, reporters, can_claim_couple_esa_award(person, period, couple)),
        holds_entered_esa_award(person, period, couple),
    )
