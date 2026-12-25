"""Which benefits count under the pensioner Council Tax Reduction schemes'
hospital rules, by nation and year.

The lists are typed here from the legislation, not read from the model: SI
2012/2885 Sch 2 para 6 as SI 2015/2041, SI 2023/16, SI 2025/39 and SI 2026/27
amended it, WSI 2013/3029 Sch 2 para 6 as WSI 2017/46 amended it, and SSI
2012/319 Sch 1 para 7 as SSI 2016/81 amended it. The single rate is the weekly
amount in each year's scheme, for 52 weeks.
"""

from itertools import product

import pytest

from policyengine_uk import Simulation

WEEKLY_SINGLE_RATE = {
    2015: 61.85,
    2016: 61.85,
    2017: 62.45,
    2018: 64.30,
    2019: 65.85,
    2020: 66.95,
    2021: 67.30,
    2022: 69.40,
    2023: 76.40,
    2024: 81.50,
    2025: 82.90,
    2026: 86.05,
}
NATIONS = ("ENGLAND", "SCOTLAND", "WALES")
PREMIUM = "council_tax_reduction_pensioner_severe_disability_premium"
STOPPED = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
CARER_STOPPED = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
CARED_FOR = "is_cared_for_by_carer_benefit_recipient"

ENGLISH_START = {
    "ADULT_DISABILITY_PAYMENT": 2023,
    "PENSION_AGE_DISABILITY_PAYMENT": 2025,
    "SCOTTISH_ADULT_DISABILITY_LIVING_ALLOWANCE": 2026,
    "CARER_SUPPORT_PAYMENT": 2025,
}
# SI 2015/2041 reg 1(2), SSI 2016/81 reg 1 and WSI 2017/46 reg 1(3).
CARER_ELEMENT_START = {"ENGLAND": 2016, "SCOTLAND": 2016, "WALES": 2017}
DISABILITY_BENEFITS = (
    "NOT_STATED",
    "PERSONAL_INDEPENDENCE_PAYMENT",
    "ADULT_DISABILITY_PAYMENT",
    "PENSION_AGE_DISABILITY_PAYMENT",
    "SCOTTISH_ADULT_DISABILITY_LIVING_ALLOWANCE",
)
CARER_BENEFITS = (
    "NOT_STATED",
    "CARERS_ALLOWANCE",
    "UNIVERSAL_CREDIT_CARER_ELEMENT",
    "CARER_SUPPORT_PAYMENT",
)


def had_started(benefit, year):
    """No Scottish payment for adults or carers began before 2022, so nobody could
    receive one, or have one stop, in the years before that."""
    return year >= 2022 or benefit not in ENGLISH_START


def listed(benefit, nation, year):
    if benefit == "UNIVERSAL_CREDIT_CARER_ELEMENT":
        return year >= CARER_ELEMENT_START[nation]
    if benefit not in ENGLISH_START or nation == "SCOTLAND":
        return True
    return nation == "ENGLAND" and year >= ENGLISH_START[benefit]


def premiums(households, year):
    """The couple's premium in each (nation, partners, other adults) household."""
    return couples_amounts(households, year, PREMIUM)[0]


def couples_amounts(households, year, *variables, **home):
    """Each variable for the couple in each household. ``home`` is entered for
    every household."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for number, (nation, couple, others) in enumerate(households):
        names = [f"{number}_{i}" for i in range(2 + len(others))]
        for i, facts in enumerate([*couple, *others]):
            facts = {"age": 80 if i < 2 else 40, **facts}
            situation["people"][names[i]] = {
                name: {year: value} for name, value in facts.items()
            }
        situation["benunits"][f"{number}_couple"] = {"members": names[:2]}
        for name in names[2:]:
            situation["benunits"][f"{name}_alone"] = {
                "members": [name],
                "would_claim_uc": {year: False},
            }
        situation["households"][f"{number}_home"] = {
            "members": names,
            "country": {year: nation},
            "region": {year: "SOUTH_EAST" if nation == "ENGLAND" else nation},
            **{name: {year: value} for name, value in home.items()},
        }
    simulation = Simulation(situation=situation)
    result = []
    for variable in variables:
        values = simulation.calculate(variable, year)
        amounts = dict(zip(situation["benunits"], values, strict=True))
        result.append([float(amounts[f"{n}_couple"]) for n in range(len(households))])
    return result


@pytest.mark.parametrize("year", WEEKLY_SINGLE_RATE)
def test_a_stopped_disability_benefit_counts_where_the_scheme_lists_it(year):
    benefits = [b for b in DISABILITY_BENEFITS if had_started(b, year)]
    cases = list(product(NATIONS, benefits, (False, True)))
    households = []
    for nation, benefit, patient_first in cases:
        couple = [
            {"aa_category": "HIGHER"},
            {STOPPED: True, "disability_benefit_stopped_by_hospital_stay": benefit},
        ]
        households.append((nation, couple[::-1] if patient_first else couple, []))
    rate = WEEKLY_SINGLE_RATE[year] * 52
    for (nation, benefit, first), amount in zip(cases, premiums(households, year)):
        expected = rate if listed(benefit, nation, year) else 0
        assert amount == pytest.approx(expected, abs=0.01), (nation, benefit, first)


@pytest.mark.parametrize("year", (2015, 2016, 2017, 2022, 2024, 2025, 2026))
def test_a_named_carer_counts_where_the_scheme_lists_their_benefit(year):
    """One of the couple pays for the hospital stay, and their carer's benefit has
    stopped. The other is named as cared for. If both carers count there is no
    premium, and otherwise the couple get the single rate."""
    visible = {
        "NOBODY": None,
        "CARERS_ALLOWANCE": {"receives_carers_allowance": True},
        "UNIVERSAL_CREDIT_CARER_ELEMENT": {"has_uc_award_with_carer_element": True},
        "CARER_SUPPORT_PAYMENT": {"receives_carer_support_payment": True},
    }
    unpaid = {
        "receives_carers_allowance": False,
        "receives_carer_support_payment": False,
        "has_uc_award_with_carer_element": False,
        CARED_FOR: False,
    }
    benefits = [b for b in CARER_BENEFITS if had_started(b, year)]
    carers = [carer for carer in visible if had_started(carer, year)]
    cases = list(product(NATIONS, benefits, benefits, carers, (False, True)))
    households = []
    for nation, stopped, stated, carer, patient_first in cases:
        couple = [
            {
                **unpaid,
                "aa_category": "HIGHER",
                CARED_FOR: True,
                "carer_benefit_for_caring_for_this_person": stated,
            },
            {
                **unpaid,
                "aa_category": "HIGHER",
                CARER_STOPPED: True,
                "carer_benefit_for_caring_for_this_person": stopped,
            },
        ]
        others = (
            []
            if carer == "NOBODY"
            else [{**unpaid, "pip_dl_category": "STANDARD", **visible[carer]}]
        )
        households.append((nation, couple[::-1] if patient_first else couple, others))
    rate = WEEKLY_SINGLE_RATE[year] * 52
    for case, amount in zip(cases, premiums(households, year)):
        nation, stopped, stated, carer, _ = case
        # What the caller says comes first, then the carer in the home.
        paid = stated if stated != "NOT_STATED" else carer
        both = listed(stopped, nation, year) and listed(paid, nation, year)
        assert amount == pytest.approx(0 if both else rate, abs=0.01), case


# The first year for each nation is the last in which its scheme names only
# Carer's Allowance, and the second the first in which it also names Universal
# Credit's carer element. By hand, for 52 weeks, with couple's allowances of 248.30,
# 252.30 and 258.15 a week in 2015-16, 2016-17 and 2017-18, and personal tax
# allowances of 10,600, 11,000 and 11,500:
# - a State Pension of 11,000 each. Tax is 20% * 400 = 80 each in 2015 and nil
#   later. The resident's carer element doesn't count at first, so the couple have
#   the single rate: 2,000 - 20% * (21,840 - 310.15 * 52) = 857.56 in 2015, and
#   2,000 - 20% * (22,000 - 314.15 * 52) = 867.16 in 2016. When it counts, each
#   partner has a carer and there is no premium: 2,000 - 20% * (22,000 - 252.30 *
#   52) = 223.92 in 2016, and 2,000 - 20% * (22,000 - 258.15 * 52) = 284.76 in 2017.
# - 14,000 each, and nobody else at home. Tax is 680 each in 2015 and 600 in 2016.
#   While the stopped carer element isn't listed, the couple keep the double rate:
#   2,000 - 20% * (26,640 - 372 * 52) = 540.80 in 2015, and 2,000 - 20% * (26,800 -
#   376 * 52) = 550.40 in 2016. When it is listed they have the single rate, and 20%
#   of the excess is more than the bill.
# The English scheme's own allowance for 2015-16 is 248.28. The model uses Housing
# Benefit's 248.30, which adds 0.21 to the reduction.
@pytest.mark.parametrize(
    "nation, year, resident_home, stated_home",
    [
        ("ENGLAND", 2015, (61.85, 857.56), (123.70, 540.80)),
        ("ENGLAND", 2016, (0, 223.92), (61.85, 0)),
        ("SCOTLAND", 2015, (61.85, 857.56), (123.70, 540.80)),
        ("SCOTLAND", 2016, (0, 223.92), (61.85, 0)),
        ("WALES", 2016, (61.85, 867.16), (123.70, 550.40)),
        ("WALES", 2017, (0, 284.76), (62.45, 0)),
        ("WALES", 2015, (61.85, 857.56), (123.70, 540.80)),
    ],
)
def test_the_carer_element_counts_from_the_year_the_scheme_lists_it(
    nation, year, resident_home, stated_home
):
    """Both partners receive Attendance Allowance, and the older one's carer's
    benefit stopped because of a hospital stay. In the first home it was Carer's
    Allowance, and a resident gets the carer element. In the second it was the
    carer element."""

    def couple(pension, stopped):
        partner = {"aa_category": "HIGHER", "state_pension": pension}
        patient = {
            CARER_STOPPED: True,
            "carer_benefit_for_caring_for_this_person": stopped,
        }
        return [{**partner, "age": 80, **patient}, {**partner, "age": 78}]

    resident = {"dla_sc_category": "HIGHER", "has_uc_award_with_carer_element": True}
    homes = [
        (nation, couple(11_000, "CARERS_ALLOWANCE"), [resident]),
        (nation, couple(14_000, "UNIVERSAL_CREDIT_CARER_ELEMENT"), []),
    ]
    amounts = [
        couples_amounts(
            [home],
            year,
            PREMIUM,
            "council_tax_reduction",
            council_tax=2_000,
            tenure_type="OWNED_OUTRIGHT",
            savings=0,
        )
        for home in homes
    ]
    for (premium, reduction), (weekly, award) in zip(
        amounts, (resident_home, stated_home)
    ):
        assert premium == [pytest.approx(weekly * 52, abs=0.01)]
        assert reduction == [pytest.approx(award, abs=0.01)]


def test_two_carers_in_the_home_of_a_couple_who_are_both_named():
    """One partner's Attendance Allowance stopped in hospital, and each partner
    has a carer in the home. In Wales only the Carer's Allowance counts."""
    allowance = {"receives_carers_allowance": True}
    support = {"receives_carer_support_payment": True}
    homes = (
        ((allowance, support), 1),
        ((support, support), 0),
        ((allowance, allowance), 2),
    )
    # Nobody's carer benefit is stated, or one partner's is Carer's Allowance.
    cases = [
        (nation, order, says, home)
        for nation, order, says, home in product(
            ("WALES", "SCOTLAND"), (False, True), (None, 0, 1), range(3)
        )
        if says is None or homes[home][1] > 0
    ]
    households = []
    for nation, order, says, home in cases:
        couple = [
            {"aa_category": "HIGHER"},
            {"would_receive_aa_or_dla_care_but_for_hospital_stay": True},
        ]
        for i, partner in enumerate(couple):
            partner[CARED_FOR] = True
            partner["carer_benefit_for_caring_for_this_person"] = (
                "CARERS_ALLOWANCE" if says == i else "NOT_STATED"
            )
        carers = homes[home][0][::-1] if order else homes[home][0]
        others = [
            {"pip_dl_category": "STANDARD", CARED_FOR: False, **carer}
            for carer in carers
        ]
        households.append((nation, couple, others))
    for case, amount in zip(cases, premiums(households, 2026)):
        nation, _, _, home = case
        counted = 2 if nation == "SCOTLAND" else homes[home][1]
        expected = 0 if counted == 2 else 86.05 * 52
        assert amount == pytest.approx(expected, abs=0.01), case
