"""Tax Credits Act 2002 ss 3 and 8, SI 2002/2007 reg 3 Rule 4."""

import pytest

from policyengine_uk import Simulation


def families(*units, year=2024, reverse=False, **options):
    situation = {"people": {}, "benunits": {}, "households": {}}
    for index, unit in enumerate(units):
        members = []
        for number, facts in enumerate(reversed(unit) if reverse else unit):
            name = f"person_{index}_{number}"
            members.append(name)
            situation["people"][name] = {
                key: {year: value} for key, value in facts.items()
            }
        situation["benunits"][f"unit_{index}"] = {
            "members": members,
            "would_claim_uc": {year: False},
            **{key: {year: value} for key, value in options.items()},
        }
        situation["households"][f"home_{index}"] = {
            "members": members,
            "region": {year: "LONDON"},
            "tenure_type": {year: "OWNED_OUTRIGHT"},
        }
    return Simulation(situation=situation)


def student(**reports):
    return {
        "age": 18,
        "current_education": "UPPER_SECONDARY",
        "weekly_hours": 16,
        "is_disabled_for_benefits": True,
        **reports,
    }


WORKER = {"age": 35, "weekly_hours": 30}
CHILD = {"age": 8, "date_of_birth": 20160405}


def test_student_cannot_claim_for_parent():
    sim = families(
        [WORKER, student(working_tax_credit_reported=3000)],
        [WORKER, student(child_tax_credit_reported=3000), CHILD],
    )
    assert sim.calculate("working_tax_credit", 2024).tolist() == [0, 0]
    assert sim.calculate("child_tax_credit", 2024).tolist() == [0, 0]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("credit", ["working", "child"])
def test_either_owner_can_report(credit, reverse):
    report = f"{credit}_tax_credit_reported"
    partner = {"age": 33}
    units = [
        [WORKER, partner, {**CHILD, report: amount}]
        for amount in (-0.01, 0, 0.01, 3000)
    ]
    for owner in (0, 1):
        unit = [WORKER.copy(), partner.copy(), CHILD]
        unit[owner][report] = 0.01
        unit[1 - owner][report] = -1
        units.append(unit)
    sim = families(*units, reverse=reverse, claims_all_entitled_benefits=False)
    code = "WTC" if credit == "working" else "CTC"
    expected = [False] * 4 + [True, True]
    for variable in (f"would_claim_{code}", f"is_{code}_eligible"):
        assert sim.calculate(variable, 2024).tolist() == expected
    # Daily rates rounded up to pennies, 365 days, no withdrawal.
    amount = 5956.8000 if credit == "working" else 4004.0500
    assert sim.calculate(f"{credit}_tax_credit", 2024).tolist() == pytest.approx(
        [0] * 4 + [amount, amount], abs=0.001
    )


@pytest.mark.parametrize("credit", ["working", "child"])
@pytest.mark.parametrize("reverse", [False, True])
def test_own_award_excludes_student(credit, reverse):
    parent = {"age": 35, "weekly_hours": 0, "child_tax_credit_reported": 1}
    report = f"{credit}_tax_credit_reported"
    young = student(**{report: 3000})
    sim = families(
        [parent, young],
        [parent, young, CHILD],
        [parent, student(**{report: 0.01})],
        [parent, student(working_tax_credit_reported=0, child_tax_credit_reported=0)],
        [parent, student()],
        [parent, student(**{report: -0.01})],
        reverse=reverse,
    )
    # SI 2002/2007 reg 7 and SI 2002/2008 reg 8, daily ceilings
    # of £1.50, £9.47 and £11.43 respectively for 365 days.
    for variable, remaining, full in (
        ("CTC_family_element", 547.5000, 547.5000),
        ("CTC_child_element", 3456.5500, 3456.5500),
        ("CTC_disabled_child_element", 0, 4171.9500),
        ("child_tax_credit", 4004.0500, 8176.0000),
    ):
        assert sim.calculate(variable, 2024).tolist() == pytest.approx(
            [0, remaining, 0, full, full, full], abs=0.001
        )


def test_own_award_and_claim_ownership_together():
    young = student(working_tax_credit_reported=3000)
    sim = families(
        [{**WORKER, "child_tax_credit_reported": 1}, young],
        [{**WORKER, "working_tax_credit_reported": 1}, young],
        [WORKER, young, CHILD],
    )
    assert sim.calculate("child_tax_credit", 2024).tolist() == [0, 0, 0]
    # A worker with their own claim keeps basic and 30-hour elements
    # (6.68 + 2.79) x 365, without the lone parent element.
    assert sim.calculate("working_tax_credit", 2024).tolist() == pytest.approx(
        [0, 3456.5500, 0], abs=0.001
    )
    assert sim.calculate("WTC_lone_parent_element", 2024).tolist() == [0, 0, 0]
    assert sim.calculate("WTC_childcare_element", 2024).tolist() == [0, 0, 0]


def test_only_qualifying_young_people_lose_responsibility():
    sim = families(
        *[
            [WORKER, student(age=age, working_tax_credit_reported=1)]
            for age in (15, 16, 18, 19, 20)
        ],
        [WORKER, student(current_education="NOT_IN_EDUCATION")],
        [WORKER, student(child_tax_credit_reported=1), {"age": 5}, {"age": 3}],
    )
    included = sim.calculate("is_CTC_child_element_included", 2024).tolist()
    assert included[:12:2] == [False] * 6
    assert included[1:12:2] == [True, False, False, False, False, False]
    assert included[12:] == [False, False, True, True]


def test_wtc_hours_after_excluding_student():
    young = student(working_tax_credit_reported=3000)
    units = []
    for offset in (-0.01, 0, 0.01):
        worker = {"age": 35, "working_tax_credit_reported": 1}
        units.extend(
            [
                [{**worker, "weekly_hours": 16 + offset}, young, CHILD],
                [
                    {**worker, "weekly_hours": 16},
                    {"age": 33, "weekly_hours": 8 + offset},
                    young,
                    CHILD,
                ],
                [{**worker, "weekly_hours": 30 + offset}, young],
            ]
        )
    sim = families(*units)
    assert sim.calculate("is_WTC_eligible", 2024).tolist() == [False] * 3 + [True] * 6


@pytest.mark.parametrize("year", range(2015, 2031))
def test_own_awards_across_tax_years(year):
    young = student(working_tax_credit_reported=1, child_tax_credit_reported=1)
    sim = families(
        [WORKER, young, {"age": 5}],
        [{**WORKER, "child_tax_credit_reported": 1}, young],
        year=year,
    )
    for credit in ("child_tax_credit", "working_tax_credit"):
        assert sim.calculate(credit, year).tolist() == [0, 0]


@pytest.mark.parametrize("year", [2011, 2012, 2014, 2015])
@pytest.mark.parametrize("credit", ["child", "working"])
@pytest.mark.parametrize("reverse", [False, True])
def test_joint_credit_correction(year, credit, reverse):
    report = f"{credit}_tax_credit_reported"
    code = "CTC" if credit == "child" else "WTC"
    units = [
        [{**WORKER, report: 100}, {"age": 33, report: correction}, {"age": 8}]
        for correction in (-100.01, -100, -99.99)
    ]
    options = dict(year=year, reverse=reverse, claims_all_entitled_benefits=False)
    # Check the award separately so a positive net claim in another unit
    # cannot require historical parameters missing from the model.
    sim = families(units[1], **options)
    # SI 2002/2008 regs 7-8: in 2015-16 the daily rates are
    # £1.49 + £7.60 for CTC and £5.36 + £5.50 + £2.22 for WTC, for 366 days.
    amount = 3326.9400 if credit == "child" else 4787.2800
    assert sim.calculate(f"{credit}_tax_credit", year).tolist() == pytest.approx(
        [0.0000 if year < 2015 else amount], abs=0.001
    )
    sim = families(*units, [WORKER, {"age": 8, report: 1}], **options)
    assert sim.calculate(f"would_claim_{code}", year).tolist() == [
        year >= 2015,
        year >= 2015,
        True,
        False,
    ]


@pytest.mark.parametrize("reverse", [False, True])
def test_sixteenth_birthday_awards(reverse):
    parent = {"age": 35, "weekly_hours": 0, "child_tax_credit_reported": 100}
    worker = {
        "age": 35,
        "weekly_hours": 16,
        "child_tax_credit_reported": 1,
        "working_tax_credit_reported": 1,
    }
    sibling = {"age": 10}
    young = student(age=16, date_of_birth=20081006, working_tax_credit_reported=3000)
    sim = families(
        [parent, young],
        [parent, young, sibling],
        [worker, young],
        [worker, young, sibling],
        [parent, {**young, "age": 17, "date_of_birth": 20071006}],
        reverse=reverse,
    )
    # Annual proxy until daily responsibility is modelled. SI 2002/2008
    # regs 7-8: 365 x (1.50 + 9.47 + 11.43), plus 365 x 9.47 per sibling.
    assert sim.calculate("child_tax_credit", 2024).tolist() == pytest.approx(
        [8176.0000, 11632.5500, 8176.0000, 11632.5500, 0.0000], abs=0.001
    )
    # Basic and lone-parent elements for 365 days at £6.68 + £6.85.
    assert sim.calculate("working_tax_credit", 2024).tolist() == pytest.approx(
        [0.0000, 0.0000, 4938.4500, 4938.4500, 0.0000], abs=0.001
    )


def test_sixteenth_birthday_boundaries():
    parent = {"age": 35, "child_tax_credit_reported": 1}
    units = []
    for report in ("working_tax_credit_reported", "child_tax_credit_reported"):
        for birth in (20080405, 20080406, 20080407, 20090405, 0):
            young = student(
                age=15 if birth == 20090405 else 16,
                date_of_birth=birth,
                months_since_last_birthday=0,
                **{report: 0.01},
            )
            units.append([parent, young])
    # Rule 4, Cases D and F cannot apply before 16. With a zero date,
    # zero months places the birthday on 6 October. The annual proxy
    # keeps 365 x (£1.50 + £9.47 + £11.43) under SI 2002/2008 reg 8.
    sim = families(*units)
    assert sim.calculate("child_tax_credit", 2024).tolist() == pytest.approx(
        [0.0000, 0.0000, 8176.0000, 8176.0000, 8176.0000] * 2, abs=0.001
    )
    # Omitting the date gives the same 6 October birthday and annual award.
    young = student(age=16, months_since_last_birthday=0, working_tax_credit_reported=1)
    sim = families([parent, young])
    assert sim.calculate("child_tax_credit", 2024).tolist() == [8176.0000]


@pytest.mark.parametrize("year", [2003, 2013, 2014, 2015])
def test_adult_child_credit_correction(year):
    def family(owner, correction):
        return [
            {
                "age": 50,
                "weekly_hours": 30,
                "child_tax_credit_reported": owner,
                "working_tax_credit_reported": owner,
            },
            {
                "age": 22,
                "child_tax_credit_reported": correction,
                "working_tax_credit_reported": correction,
            },
            {"age": 8},
        ]

    options = dict(year=year, claims_all_entitled_benefits=False)
    offsets = family(0.01, -0.01)
    if year < 2015:
        # A zero family total must not require missing historical rates.
        sim = families(offsets, offsets[::-1], **options)
        for credit in ("child_tax_credit", "working_tax_credit"):
            assert sim.calculate(credit, year).tolist() == [0.0000, 0.0000]

    # Whole-family totals of -1p, zero, half a penny and 1p. A positive
    # family total alone cannot establish a claim for the parent.
    units = [family(0.01, amount) for amount in (-0.02, -0.01, -0.005, 0)]
    units.extend(family(owner, 0.02) for owner in (-0.01, 0))
    sim = families(*units, *(unit[::-1] for unit in units), **options)
    expected = [year >= 2015, year >= 2015, True, True, False, False]
    for claim in ("would_claim_CTC", "would_claim_WTC"):
        assert sim.calculate(claim, year).tolist() == expected * 2


@pytest.mark.parametrize("reverse", [False, True])
def test_sixteenth_birthday_by_months(reverse):
    parent = {"age": 35, "weekly_hours": 0, "child_tax_credit_reported": 1}
    young = student(age=16, working_tax_credit_reported=1)
    units = [
        [parent, {**young, "months_since_last_birthday": months}] for months in range(8)
    ]
    sim = families(*units, [parent, young], reverse=reverse)
    # October back to May is after 6 April. Six months (also the
    # age-only default) lands on it. Annual CTC is 365 x £22.40.
    assert sim.calculate("child_tax_credit", 2024).tolist() == pytest.approx(
        [8176.0000] * 6 + [0.0000] * 3, abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_sixteenth_birthday_entries_are_personal(reverse):
    parent = {"age": 35, "child_tax_credit_reported": 1}
    young = student(age=16, child_tax_credit_reported=0.01)
    october = {**young, "months_since_last_birthday": 0}
    april = {**october, "date_of_birth": 20080406}
    late = {**young, "date_of_birth": 20081006, "months_since_last_birthday": 7}
    defaults = {**young, "date_of_birth": 0, "months_since_last_birthday": 6}
    sim = families(
        [parent, october, april],
        [parent, late, defaults],
        [parent, young],
        reverse=reverse,
    )
    # The date takes precedence. Only the October birthdays count.
    expected = [[False, True, False], [False, True, False], [False, False]]
    included = sim.calculate(
        "is_child_or_qualifying_young_person_for_child_tax_credit", 2024
    )
    assert included.tolist() == [
        value for unit in expected for value in (unit[::-1] if reverse else unit)
    ]
