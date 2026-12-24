"""Which benefits count under the pensioner Council Tax Reduction schemes'
hospital rules, by nation and year.

The lists are typed here from the legislation, not read from the model: SI
2012/2885 Sch 2 para 6 as SI 2023/16, SI 2025/39 and SI 2026/27 amended it, WSI
2013/3029 Sch 2 para 6, and SSI 2012/319 Sch 1 para 7. The single rate is the
weekly amount in each year's scheme, for 52 weeks.
"""

from itertools import product

import pytest

from policyengine_uk import Simulation

WEEKLY_SINGLE_RATE = {2022: 69.40, 2023: 76.40, 2024: 81.50, 2025: 82.90, 2026: 86.05}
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


def listed(benefit, nation, year):
    if benefit not in ENGLISH_START or nation == "SCOTLAND":
        return True
    return nation == "ENGLAND" and year >= ENGLISH_START[benefit]


def premiums(households, year):
    """The couple's premium in each (nation, partners, other adults) household."""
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
        }
    simulation = Simulation(situation=situation)
    amounts = dict(
        zip(situation["benunits"], simulation.calculate(PREMIUM, year), strict=True)
    )
    return [float(amounts[f"{n}_couple"]) for n in range(len(households))]


@pytest.mark.parametrize("year", WEEKLY_SINGLE_RATE)
def test_a_stopped_disability_benefit_counts_where_the_scheme_lists_it(year):
    cases = list(product(NATIONS, DISABILITY_BENEFITS, (False, True)))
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


@pytest.mark.parametrize("year", (2022, 2024, 2025, 2026))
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
    cases = list(
        product(NATIONS, CARER_BENEFITS, CARER_BENEFITS, visible, (False, True))
    )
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
