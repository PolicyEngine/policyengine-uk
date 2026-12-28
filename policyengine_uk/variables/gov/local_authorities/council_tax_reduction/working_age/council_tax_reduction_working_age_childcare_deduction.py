from datetime import date

from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import exact_amount, round_to_penny
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.utils.supplied_inputs import replaces_definition
from policyengine_uk.utils.uc_childcare_charges import (
    possible_partner,
    uc_childcare_charges,
)
from policyengine_uk.variables.gov.dwp.universal_credit.childcare_element.uc_childcare_element import (
    uc_childcare_element,
    uc_childcare_element_by_assessment_period,
)
from policyengine_uk.variables.gov.dwp.universal_credit.childcare_element.uc_maximum_childcare_element_amount import (
    uc_maximum_childcare_element_amount,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    has_trading_loss,
    working_age_applicant_or_partner,
    working_age_child,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._earnings import (
    london_disregard_schemes,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age.council_tax_reduction_working_age_earnings_disregard import (
    london_childcare_charges,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
)


def _within_childcare_age(person, period):
    """Count the whole year containing the first September Monday after
    birthday 15 (16 for a disabled child). SSI 2021/249 reg 77(7) and
    WSI 2013/3029 Sch 6 para 21(6).
    """
    disabled = (
        person("is_disabled_for_benefits", period)
        | person("is_severely_disabled_for_benefits", period)
        | person("is_blind", period)
        | (person("attendance_allowance", period) > 0)
        | person("would_receive_aa_or_dla_care_but_for_hospital_stay", period)
        | person(
            "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
            period,
        )
        | (person("dla_sc", period) > 0)
        | (person("pip_dl", period) > 0)
        # SSI 2021/249 reg 77(15)(a) includes either component of PIP or DLA.
        | (
            is_scotland_scheme(person.household("country", period))
            & ((person("pip_m", period) > 0) | (person("dla_m", period) > 0))
        )
        | (person("child_disability_payment", period) > 0)
        | (person("adult_disability_payment", period) > 0)
        | (person("armed_forces_independence_payment", period) > 0)
    )
    # The cutoff has passed only if the birthday preceded last September's
    # first Monday. A birthday on that Monday qualifies until next year.
    previous_year = period.start.year - 1
    monday = 1 + (-date(previous_year, 9, 1).weekday()) % 7
    birth_year_limit = previous_year - where(disabled, 16, 15)
    return birth_day(person, period) >= birth_year_limit * 10_000 + 900 + monday


def _uc_elements(benunit, period, parameters):
    """The Universal Credit childcare element in float64: a yearly amount for
    each of the year's twelve assessment periods, whose limits can differ.

    Core stores the element as float32, which can fall just below the amount
    that gives a weekly half penny. Where the model's own formulas give the
    element, work it out again from the costs and the maximum. Otherwise take
    the supplied or reformed amount, to the penny if it was stored from one."""

    def stored(variable):
        return exact_amount(benunit(variable.__name__, period))

    if replaces_definition(benunit, uc_childcare_element, period):
        return [stored(uc_childcare_element)] * MONTHS_IN_YEAR
    if replaces_definition(benunit, uc_maximum_childcare_element_amount, period):
        maximum = stored(uc_maximum_childcare_element_amount)
    else:
        maximum = uc_maximum_childcare_element_amount.formula(
            benunit, period, parameters
        )
    p = parameters(period).gov.dwp.universal_credit.elements.childcare
    charges = uc_childcare_charges(benunit, period, reconstruct_pennies=True)
    elements = uc_childcare_element_by_assessment_period(
        benunit, period, parameters, maximum, charges * p.coverage_rate
    )
    claimed = benunit("uc_childcare_element_claimed", period)
    return [where(claimed, element, 0) for element in elements]


def _weekly_charges(elements, year, first, end, share_covered):
    """Weekly charges behind the elements of the periods that end in the dates.

    Reg 78(3): the element divided by the share of costs it covers and by 52,
    to the nearest penny. The model rounds half a penny up. An interval in
    which no period ends takes the year's average.
    """
    ends = [date(year, month, 5) for month in range(5, 13)]
    ends += [date(year + 1, month, 5) for month in range(1, 4)]
    # The last period ends on 5 April, after Scotland's financial year.
    ends.append(date(year + 1, 3, 31))
    within = [
        element for element, day in zip(elements, ends) if first <= day < end
    ] or elements
    if all(np.array_equal(element, within[0]) for element in within):
        element = within[0]
    else:
        element = sum(within) / len(within)
    return round_to_penny(element / share_covered / WEEKS_IN_YEAR, round_down=False)


def _uc_deduction(elements, share_covered, weekly_cap, year):
    """Spread costs uniformly over Scotland's financial year (SSI 2021/249 reg 2)."""
    start = date(year, 4, 1)
    end = date(year + 1, 4, 1)
    duration = end - start
    deduction = 0
    # Core stores changes newest first. Cap each interval before weighting.
    for rate in weekly_cap.values_list:
        if rate.instant_str >= end.isoformat():
            continue
        # Core uses 0000-01-01 for an open start. Clamp it before parsing.
        first = date.fromisoformat(max(start.isoformat(), rate.instant_str))
        share = (end - first) / duration
        weekly_charges = _weekly_charges(elements, year, first, end, share_covered)
        deduction += min_(weekly_charges, rate.value) * share
        if first == start:
            break
        end = first
    return deduction * WEEKS_IN_YEAR


class council_tax_reduction_working_age_childcare_deduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age council tax reduction childcare charges deduction"
    documentation = (
        "Annual relevant childcare charges deducted from a working-age "
        "applicant's income in Scotland or Wales, in Newham from 2023–24, and "
        "in Merton and Kingston upon Thames from 2025–26. "
        "In Scotland and Wales, without Universal Credit, "
        "only the applicant's and partner's charges and those of their "
        "eligible children count. The whole tax year containing the first "
        "Monday in September after age 15 (16 if disabled) counts. "
        "In this calculation, "
        "the formula deducts the charges, up to a weekly maximum, where a "
        "lone parent, or both members of a couple, work 16 hours or more a "
        "week (remunerative work). Wales deducts "
        "them first from earnings after the earnings disregards, then from "
        "the applicant family's counted Working Tax Credit and Child Tax "
        "Credit, never reducing those amounts below zero or reducing other "
        "income. "
        "Scotland deducts them from earnings plus unearned income "
        "(council_tax_reduction_working_age_applicable_income). From "
        "April 2022 there is no separate tax credit limb under regulations "
        "38(2)(d) and (3), or 42(2)(c) and (3), because that income base "
        "already includes Working Tax Credit and Child Tax Credit. "
        "The model does not separately implement the pre-April 2022 "
        "Scottish low-earnings tax-credit deduction in SSI 2012/303 "
        "regulation 27(1)(c) and (2) (#2937). Where earnings are below the "
        "lower of relevant childcare charges and the applicable maximum "
        "deduction, and the applicant or partner receives Working Tax "
        "Credit or Child Tax Credit, those provisions deduct charges from "
        "earnings plus the appropriate credit, subject to the family "
        "maximum. The model applies its post-April 2022 Scottish "
        "income-base treatment to earlier years. "
        "A Scottish "
        "applicant with Universal Credit deducts the Universal Credit "
        "childcare costs element grossed up to the full cost. The calculation "
        "rounds weekly charges to the nearest penny, halves up, before "
        "applying each weekly cap. The deduction cannot be negative. "
        "A Welsh applicant with Universal Credit uses the Secretary of "
        "State's income figure, which has no childcare deduction. Each cap "
        "depends on how many children in the family have relevant childcare "
        "charges paid in respect of them: the formula counts the children "
        "with positive childcare_expenses (within the age limit for the "
        "non-UC calculation), and takes the two-or-more-children "
        "cap only where at least two of them have charges. Where the family's "
        "charges sit on an adult rather than on any child, the formula still "
        "deducts them, at the one-child cap. In Scotland and Wales the formula "
        "does not model the incapacity, hospital and prison cases for "
        "couples. "
        "The three London schemes allow the charges, up to £175 a week for "
        "one child and £300 for more, to an applicant without Universal "
        "Credit who is a lone parent working 16 hours or more a week, or a "
        "couple where both do or one does and the other is incapacitated. "
        "The model reads incapacity from a disability premium, an ESA "
        "component paid with contributory ESA, a listed disability benefit, "
        "including one that stopped in hospital, or an entry of "
        "limited_capability_for_work_for_196_days, which is the route for a "
        "partner with National Insurance credits only. It has no input for "
        "any other hospital patient, or for a partner in prison. "
        "The schemes also count some people as working while they are away "
        "from work. The model reads weekly_hours and knows nothing of the "
        "absence, so enter 16 or more hours for such a person only if they "
        "worked at least 16 hours a week immediately before it. The model "
        "then counts the whole year's charges, also after the period below "
        "ends. For sickness it is up to 28 weeks on statutory sick pay, ESA, the lower rate of "
        "short-term Incapacity Benefit or Income Support for incapacity, or "
        "with National Insurance credits for incapacity or limited "
        "capability for work. For maternity, paternity, shared "
        "parental or adoption leave (and parental bereavement leave in "
        "Newham) the person must be entitled to the statutory pay for that "
        "leave, to Maternity Allowance, or to Income Support under paragraph "
        "14B of Schedule 1B to the Income Support (General) Regulations 1987. "
        "The period ends with the leave or, if sooner, with that "
        "entitlement (or, while the childcare element of Working Tax Credit "
        "is in payment then, with that element). Someone on unpaid leave "
        "does not count, so enter their hours as 0. These rules serve the "
        "childcare charges only. For the extra £17.10 earnings disregard the "
        "schemes do not count hours that someone is away from, but the model "
        "does, so an entry made for this purpose can open that disregard "
        "wrongly. It takes every charge entered to be for "
        "care of a kind the schemes allow. They allow care until the first "
        "Monday in September after a child's fifteenth birthday, or the "
        "sixteenth for a disabled child. "
        "council_tax_reduction_eligible_childcare_expenses says how much of "
        "the spending is for care the scheme counts. Without it the model "
        "counts the whole year's charges for a child under 15 on 6 October "
        "(16 if disabled), or if a supplied birth date puts the September "
        "cut-off beyond the tax year. Otherwise it counts none. childcare_expenses stays at everything the "
        "family spends: Universal Credit, Tax-Free Childcare and other "
        "benefits read it too. The charges come off "
        "earnings after the earnings disregards, then off tax credits, as in "
        "Wales (council_tax_reduction_applicable_income). In other English "
        "councils nothing reads this amount."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/27/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/28/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/38",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/42",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/77",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/78",
        "https://www.legislation.gov.uk/wsi/2012/3144/schedule/6/paragraph/20/made",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/20",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/21",
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf",
        "https://www.newham.gov.uk/downloads/file/5876/council-tax-reduction-scheme-2023",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
        "https://www.kingston.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%202026%20-%202027.pdf",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.local_authorities
        scot = p.scotland.council_tax_reduction.working_age
        wales = p.wales.council_tax_reduction.working_age
        scotland = is_scotland_scheme(benunit.household("country", period))
        person = benunit.members
        claimant_or_partner = working_age_applicant_or_partner(person, period)
        child = working_age_child(person, period)
        legacy_child = child & _within_childcare_age(person, period)
        # Each cap depends on the children "in respect of whom relevant
        # childcare charges are paid" (WSI 2013/3029 Sch 6 para 20(3); SSI
        # 2021/249 regs 38(4) and 42(4)), not on all the family's children.
        # Charges entered on an adult count towards the deduction at the
        # one-child cap.
        expenses = max_(person("childcare_expenses", period), 0)
        children_with_charges = benunit.sum(child & (expenses > 0))
        two_or_more = children_with_charges >= 2
        has_universal_credit = benunit(
            "council_tax_reduction_working_age_has_universal_credit", period
        )
        # Without Universal Credit: charges paid, capped, where the lone parent
        # or both members of the couple are in remunerative work.
        hours_threshold = where(
            scotland,
            scot.earnings_disregard.remunerative_work_hours,
            wales.earnings_disregard.remunerative_work_hours,
        )
        in_work = person("weekly_hours", period) >= benunit.project(hours_threshold)
        all_claimants_in_work = benunit.sum(claimant_or_partner & ~in_work) == 0
        payer = claimant_or_partner | possible_partner(person, period)
        charges = benunit.sum(expenses * (payer | legacy_child))
        legacy_two_or_more = benunit.sum(legacy_child & (expenses > 0)) >= 2
        weekly_cap = where(
            scotland,
            where(
                legacy_two_or_more,
                scot.childcare.maximum_two_or_more_children,
                scot.childcare.maximum_one_child,
            ),
            where(
                legacy_two_or_more,
                wales.childcare.maximum_two_or_more_children,
                wales.childcare.maximum_one_child,
            ),
        )
        # Scotland, from 1 April 2022: the model applies the reg 38(4)
        # maximum to the whole ordinary reg 38(2)(c) deduction. Although
        # (4) names (2)(d), that head borrows "deducting" from (c), and
        # (3)(a) retains a (c) cross-reference. This reading keeps the
        # whole-deduction cap in SSI 2012/303 reg 27(1)(c) and (3).
        legacy = where(
            benunit.any(legacy_child) & all_claimants_in_work,
            min_(charges, weekly_cap * WEEKS_IN_YEAR),
            0,
        )
        # Merton and Kingston paras 57 and 58, Newham paras 57 and 58B.
        areas, _ = london_disregard_schemes(benunit, period, parameters)
        legacy = where(
            np.logical_or.reduce(areas) & ~has_trading_loss(benunit, period),
            london_childcare_charges(benunit, period, parameters, for_income=True),
            legacy,
        )
        elements = _uc_elements(benunit, period, parameters)
        share_covered = scot.childcare.universal_credit_costs_covered
        ctr = parameters.gov.local_authorities.scotland.council_tax_reduction
        caps = ctr.working_age.childcare
        year = period.start.year
        scotland_uc = where(
            two_or_more,
            _uc_deduction(
                elements,
                share_covered,
                caps.universal_credit_maximum_two_or_more_children,
                year,
            ),
            _uc_deduction(
                elements,
                share_covered,
                caps.universal_credit_maximum_one_child,
                year,
            ),
        )
        deduction = where(
            has_universal_credit,
            where(scotland, scotland_uc, 0),
            legacy,
        )
        return max_(deduction, 0)
