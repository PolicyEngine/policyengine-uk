"""The education bar on Carer Support Payment never adds a carer to a couple.

SSI 2023/302 reg 13 ends the entitlement of some people under 20 in education
or training. ``is_barred_from_carer_support_payment_by_education`` says whether
it does. It doesn't show who a couple care for, so it can't be the reason that
two partners count as caring for two different people.

Each test draws couples and calculates them twice, as drawn and with the input
false for everyone. It does so with every amount worked out by the model, and
with each input that can supply or take away an entitlement. Then:

1. ``partners_care_for_same_severely_disabled_person`` is the same, exactly.
2. No couple has more partners entitled to a carer benefit, or more Carer
   Support Payment before overlapping benefits.
3. The Universal Credit carer element, the Pension Credit carer addition and the
   carer premiums, Council Tax Reduction's included, are never higher, with three
   exceptions that follow from other rules:
   - A couple who care for the same person can gain their one carer element
     where the award passes to a partner in full-time education, who needs it
     for the element (Universal Credit Regulations 2013 reg 30(1)(b)).
   - The payment kept the element from the other partner (Social Security
     Contributions and Benefits Act 1992 s. 70(7ZC) and (7A)), and the one who
     had it could have only the element for limited capability (reg 29(4)). A
     couple in which nobody has the payment any more can gain the carer element.
   - Losing the payment can start a Universal Credit award, and Scotland's
     Council Tax Reduction counts a carer element in payment (SSI 2021/249 Sch 1
     para 6(1)(c)). In these couples it adds a premium only where the caller
     says that a carer is not entitled.
4. Outside Scotland, and from age 20, nothing changes at all.

Two more tests check 1 where the award itself is unusual: a reform that sets
the rate of Carer Support Payment to nil, which leaves no award for the bar to
end, and a supplied Carer's Allowance amount below zero.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

COUPLES = 160
INPUT = "is_barred_from_carer_support_payment_by_education"
SAME_PERSON = "partners_care_for_same_severely_disabled_person"
AWARD = 4_495.40
# Every input that supplies an award or an entitlement, with the values drawn.
SUPPLIED = {
    "carer_support_payment_pre_couple_limit": (0, AWARD),
    "carer_support_payment_pre_overlap": (0, AWARD),
    "carer_support_payment": (0, AWARD),
    "carers_allowance_pre_couple_limit": (0, AWARD),
    "carers_allowance_pre_overlap": (0, AWARD),
    "carers_allowance": (0, AWARD),
    "receives_carer_support_payment": (False, True),
    "receives_carers_allowance": (False, True),
    "receives_carer_benefit": (False, True),
    "is_entitled_to_carer_benefit": (False, True),
}
CARER_AMOUNTS = (
    "uc_carer_element",
    "carer_minimum_guarantee_addition",
    "carer_premium",
    "council_tax_reduction_carer_premium",
    "council_tax_reduction_working_age_carers",
)
AWARDS = ("universal_credit", "pension_credit", "council_tax_reduction")


def drawn_couples(seed, supplied):
    """Couples who mostly care, claim and report an award, one or both of them
    under 20 and barred, in either order. The input is also drawn for people
    it can't touch: those aged 20 or over, and those outside Scotland."""
    rng = np.random.default_rng(seed)

    def pick(*values):
        return values[rng.integers(len(values))]

    couples = []
    for _ in range(COUPLES):
        partners = []
        for age in (pick(16, 17, 19, 19, 20), pick(18, 19, 20, 25, 40, 70)):
            person = {
                "age": age,
                "care_hours": pick(0, 34, 35, 35, 35),
                "carers_allowance_reported": pick(0, 4_000, 4_000),
                "would_claim_carers_allowance": pick(True, True, True, False),
                "cares_for_severely_disabled_person": pick(True, True, True, False),
                "employment_income": pick(0, 0, 0, 10_608, 10_608.52, 20_000),
                "is_in_full_time_education_for_carers_allowance": pick(
                    False, False, True
                ),
                "uc_limited_capability_for_WRA": pick(False, False, False, True),
                "is_claimant_or_partner": True,
                INPUT: pick(True, True, False),
            }
            if supplied:
                person[supplied] = pick(*SUPPLIED[supplied])
            partners.append(person)
        if rng.integers(2):
            partners.reverse()
        couples.append((pick("SCOTLAND", "SCOTLAND", "SCOTLAND", "ENGLAND"), partners))
    return couples


def calculate(couples, year, barred, reform=None):
    people, benunits, households = {}, {}, {}
    for i, (country, partners) in enumerate(couples):
        names = [f"c{i}_{j}" for j in range(2)]
        for name, person in zip(names, partners):
            inputs = person if barred else {**person, INPUT: False}
            people[name] = {key: {year: value} for key, value in inputs.items()}
        benunits[f"b{i}"] = {"members": names}
        households[f"h{i}"] = {
            "members": names,
            "country": {year: country},
            "council_tax": {year: 1_500},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


@pytest.mark.parametrize("supplied", [None, *SUPPLIED])
def test_the_education_input_never_adds_a_carer(supplied):
    year = 2025 + ([None, *SUPPLIED].index(supplied) % 3)
    couples = drawn_couples(3232, supplied)
    without = calculate(couples, year, barred=False)
    with_bar = calculate(couples, year, barred=True)

    same = with_bar.calculate(SAME_PERSON, year)
    np.testing.assert_array_equal(same, without.calculate(SAME_PERSON, year))

    def by_couple(simulation, name):
        return simulation.calculate(name, year).reshape(COUPLES, 2)

    entitled = by_couple(with_bar, "is_entitled_to_carer_benefit")
    entitled_before = by_couple(without, "is_entitled_to_carer_benefit")
    assert (entitled.sum(axis=1) <= entitled_before.sum(axis=1)).all()
    payment = "carer_support_payment_pre_overlap"
    assert (
        by_couple(with_bar, payment).sum(axis=1)
        <= by_couple(without, payment).sum(axis=1)
    ).all()

    student = by_couple(with_bar, "is_in_full_time_education_for_carers_allowance")
    passes_to_student = same & (entitled & ~entitled_before & student).any(axis=1)
    limited = by_couple(without, "uc_limited_capability_for_WRA")
    freed = same & (entitled_before & limited).any(axis=1) & ~entitled.any(axis=1)
    award_starts = (with_bar.calculate("universal_credit", year) > 0) & (
        without.calculate("universal_credit", year) == 0
    )
    for name in CARER_AMOUNTS:
        after = with_bar.calculate(name, year)
        before = without.calculate(name, year)
        higher = after > before
        if name == "uc_carer_element":
            higher &= ~((passes_to_student | freed) & (before == 0))
        elif supplied == "is_entitled_to_carer_benefit":
            if name.startswith("council_tax_reduction"):
                higher &= ~award_starts
        assert not higher.any(), (name, np.flatnonzero(higher)[:5])

    touched = np.array(
        [
            country == "SCOTLAND" and any(p[INPUT] and p["age"] < 20 for p in partners)
            for country, partners in couples
        ]
    )
    assert touched.any() and not touched.all()
    for name in CARER_AMOUNTS + ("universal_credit", "pension_credit"):
        np.testing.assert_array_equal(
            with_bar.calculate(name, year)[~touched],
            without.calculate(name, year)[~touched],
        )


def test_a_nil_rate_leaves_no_award_for_the_bar_to_end():
    year = 2026
    rate = "gov.social_security_scotland.carer_support_payment.rate"
    couples = drawn_couples(3232, None)
    without, with_bar = (
        calculate(couples, year, barred, {rate: {str(year): 0}})
        for barred in (False, True)
    )
    assert not without.calculate("carer_support_payment", year).any()
    for name in (SAME_PERSON, *CARER_AMOUNTS, "universal_credit"):
        np.testing.assert_array_equal(
            with_bar.calculate(name, year), without.calculate(name, year), name
        )


@pytest.mark.parametrize("amount", [-100, -AWARD])
def test_a_negative_amount_does_not_let_the_bar_change_the_default(amount):
    year = 2026
    couples = [
        (
            country,
            [{**p, "carers_allowance_pre_couple_limit": amount} for p in partners],
        )
        for country, partners in drawn_couples(3232, None)
    ]
    without = calculate(couples, year, barred=False).calculate(SAME_PERSON, year)
    with_bar = calculate(couples, year, barred=True).calculate(SAME_PERSON, year)
    np.testing.assert_array_equal(with_bar, without)


def training_couple(reverse, same, lcwra=None, esa=0, barred=True):
    # The elder attends a part-time course (no reg 13 partner exception).
    younger = {
        "age": 19,
        "care_hours": 35,
        "is_claimant_or_partner": True,
        "carers_allowance_reported": 4_000,
        "is_in_approved_training": True,
        "age_started_or_accepted_current_education_or_training": 19,
        INPUT: True,
        "esa_contrib_reported": esa,
        "uc_limited_capability_for_WRA": lcwra == "younger",
    }
    elder = {
        "age": 25,
        "care_hours": 35,
        "is_claimant_or_partner": True,
        "uc_limited_capability_for_WRA": lcwra == "elder",
    }
    partners = [elder, younger] if reverse else [younger, elder]
    sim = calculate([("SCOTLAND", partners)], 2026, barred)
    sim.set_input(SAME_PERSON, 2026, [same])
    return sim


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("same", [True, False])
@pytest.mark.parametrize("lcwra", ["elder", "younger", None])
def test_carer_element_follows_transferred_award(reverse, same, lcwra):
    sim = training_couple(reverse, same, lcwra)
    order = slice(None, None, -1 if reverse else 1)
    np.testing.assert_allclose(
        sim.calculate("carer_support_payment", 2026)[order], [0, AWARD], atol=0.01
    )
    if same and lcwra == "elder":
        assert sim.calculate("uc_LCWRA_element", 2026)[0] == pytest.approx(
            5157.60, abs=0.01
        )
        # £666.97 x 12 + £5,157.60 LCWRA - £4,495.40 CSP.
        assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
            8665.84, abs=0.01
        )
    expected = [not same and lcwra != "younger", lcwra != "elder"]
    np.testing.assert_array_equal(
        sim.calculate("uc_carer_element_included_for_claimant", 2026)[order], expected
    )
    assert sim.calculate("uc_carer_element", 2026)[0] == pytest.approx(
        sum(expected) * 209.34 * 12, abs=0.01
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_equal_age_transfer_follows_csp_in_either_order(reverse):
    sim = training_couple(reverse, True)
    sim.set_input("age", 2026, [19, 19])
    np.testing.assert_array_equal(
        sim.calculate("uc_carer_element_included_for_claimant", 2026),
        [reverse, not reverse],
    )


@pytest.mark.parametrize("barred", [True, False])
def test_no_transfer_leaves_the_elders_award_and_its_effect(barred):
    sim = training_couple(False, True, "elder", barred=barred)
    # The elder already had CSP, and has the LCWRA element, so only that one.
    # Nobody else can have the carer element for the person the elder has CSP
    # for (SSCBA 1992 s. 70(7ZC) and (7A)). Removing a losing candidate changes
    # nothing.
    sim.set_input("carers_allowance_reported", 2026, [0, 4000])
    np.testing.assert_array_equal(
        sim.calculate("uc_carer_element_included_for_claimant", 2026), [False, False]
    )


def test_transfer_can_increase_cash_after_overlap():
    before, after = [
        training_couple(False, True, esa=4500, barred=bar) for bar in (False, True)
    ]
    for sim, candidate in [(before, [AWARD, 0]), (after, [0, AWARD])]:
        np.testing.assert_allclose(
            sim.calculate("carer_support_payment_pre_overlap", 2026),
            candidate,
            atol=0.01,
        )
        assert sim.calculate("uc_carer_element", 2026)[0] == pytest.approx(
            2512.08, abs=0.01
        )
    for name, weekly in [
        ("carer_support_payment", 86.45),
        ("scottish_carer_supplement", 11.70),
    ]:
        np.testing.assert_array_equal(before.calculate(name, 2026), [0, 0])
        np.testing.assert_allclose(
            after.calculate(name, 2026), [0, weekly * 52], atol=0.01
        )


@pytest.mark.parametrize("reverse", [False, True])
def test_reported_carer_keeps_entitlement_at_full_overlap(reverse):
    sim = training_couple(reverse, True, esa=5_000, barred=False)
    order = slice(None, None, -1 if reverse else 1)
    # Overlap removes payment, leaving the elected carer's entitlement.
    np.testing.assert_array_equal(sim.calculate("carer_support_payment", 2026), [0, 0])
    np.testing.assert_array_equal(
        sim.calculate("uc_carer_element_included_for_claimant", 2026)[order],
        [True, False],
    )
