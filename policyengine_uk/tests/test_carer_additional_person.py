"""SSI 2023/302 regs 14B and 16(1B), using synthetic households."""

import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tax_benefit_system import statutory_parameters


def household(count, year=2026, country="SCOTLAND", **inputs):
    person = dict(
        age=40,
        care_hours=35,
        would_claim_carers_allowance=True,
        carer_additional_people_count=count,
    )
    person.update(inputs)
    return Simulation(
        situation={
            "people": {"p": {name: {year: value} for name, value in person.items()}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "country": {year: country}}},
        }
    )


def test_two_cared_for_people_2026():
    sim = household(1)
    assert sim.calculate("carer_support_payment", 2026)[0] == pytest.approx(52 * 86.45)
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        52 * 10.40
    )


@pytest.mark.parametrize(
    "count, year, inputs, expected",
    [
        (2, 2026, {}, 2 * 52 * 10.40),
        (1, 2015, {}, 0),
        (1, 2025, {}, 0),
        (1, 2026, {"care_hours": 34}, 0),
        (1, 2026, {"age": 72, "state_pension": 52 * 100}, 0),
        (1, 2026, {"age": 72, "state_pension": 52 * 50}, 52 * 10.40),
        (1, 2026, {"care_hours": 0, "carer_support_payment": 13 * 86.45}, 13 * 10.40),
    ],
)
def test_award_weeks(count, year, inputs, expected):
    sim = household(count, year, **inputs)
    assert sim.calculate("carer_additional_person_payment", year)[0] == pytest.approx(
        expected
    )


@pytest.mark.parametrize("weeks", [1, 13, 52])
def test_supplied_scottish_award(weeks):
    sim = household(1, age=46, carer_support_payment=weeks * 86.45)
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        weeks * 10.40
    )


@pytest.mark.parametrize("pension", [50, 86.44, 86.45])
def test_mover_after_overlap(pension):
    sim = household(
        1,
        country="NORTHERN_IRELAND",
        age=72,
        state_pension=52 * pension,
        carer_support_payment=13 * (86.45 - pension),
    )
    expected = 13 * 10.40 if pension < 86.45 else 0
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize(
    "weeks, payable, expected", [(0, 100, 0), (12, 100, 124.80), (13, 0, 0)]
)
def test_known_award_weeks(weeks, payable, expected):
    sim = household(
        1, carer_support_payment=payable, carer_additional_person_weeks=weeks
    )
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        expected
    )


@pytest.mark.parametrize(
    "weeks, inputs, expected",
    [
        (1, dict(age=72, state_pension=51 * 86.45), 10.40),
        (2, dict(age=72, state_pension=50 * 86.45), 20.80),
        (
            1,
            dict(
                age=72,
                state_pension=12 * 86.45,
                carer_support_payment_pre_overlap=13 * 86.45,
            ),
            10.40,
        ),
        (
            1,
            dict(
                country="ENGLAND",
                age=72,
                state_pension=52 * 86.45,
                carer_support_payment=86.45,
            ),
            10.40,
        ),
        (0, {}, 0),  # Additional care ended before the award.
        (1, {}, 10.40),  # Additional care began in the last week.
        (25, dict(employment_income=7800), 260.00),
        (52, {}, 540.80),
    ],
)
def test_payable_weeks_within_year(weeks, inputs, expected):
    sim = household(1, carer_additional_person_weeks=weeks, **inputs)
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        expected
    )


@pytest.mark.parametrize(
    "pension, paid, expected",
    [
        (86.44, 0.02, 20.80),
        (86.45, 86.45, 10.40),
        (86.45, 172.90, 20.80),
        (86.46, 86.45, 10.40),
    ],
)
def test_mover_estimate_at_full_annual_overlap(pension, paid, expected):
    # At or above full overlap the pension cannot have been constant
    # during the reported payment. Estimate using unreduced paid weeks.
    sim = household(
        1,
        country="ENGLAND",
        age=72,
        state_pension=52 * pension,
        carer_support_payment=paid,
    )
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        expected
    )


def test_payment_flows_to_cash_totals_once():
    before, after = (household(n, private_pension_income=16000) for n in (0, 1))
    for name in (
        "household_benefits",
        "gov_spending",
        "household_net_income",
        "hbai_benefits",
        "hbai_household_net_income",
    ):
        delta = after.calculate(name, 2026) - before.calculate(name, 2026)
        assert delta[0] == pytest.approx(52 * 10.40, abs=0.01), name
    for name in (
        "income_tax",
        "social_security_income",
        "uc_unearned_income",
        "housing_benefit_applicable_income",
        "pension_credit_income",
        "council_tax_reduction_applicable_income",
        "universal_credit",
        "housing_benefit",
        "pension_credit",
        "council_tax_benefit",
        "scottish_carer_supplement",
    ):
        np.testing.assert_array_equal(
            after.calculate(name, 2026), before.calculate(name, 2026)
        )


def test_rate_changes():
    # The processed annual tree uses an April snapshot for the whole year.
    rate = statutory_parameters().get_child(
        "gov.social_security_scotland.carer_additional_person_payment.rate"
    )
    for date, expected in [
        ("2026-03-14", 0),
        ("2026-03-15", 10),
        ("2026-04-04", 10),
        ("2026-04-05", 10.40),
    ]:
        assert rate.get_at_instant(date) == expected


def test_default_in_all_nations():
    rng = np.random.default_rng(3495)
    situation = {"people": {}, "benunits": {}, "households": {}}
    countries = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
    for i, country in enumerate(countries * 4):
        key = str(i)
        situation["people"][key] = {
            "age": {2026: int(rng.integers(25, 60))},
            "care_hours": {2026: 35 if i < 8 else 0},
            "employment_income": {2026: int(rng.integers(0, 5000))},
            "would_claim_carers_allowance": {2026: True},
        }
        situation["benunits"][key] = {"members": [key]}
        situation["households"][key] = {"members": [key], "country": {2026: country}}
    default = Simulation(situation=situation)
    assert np.count_nonzero(default.calculate("carer_support_payment", 2026)) == 2
    assert not default.calculate("carer_additional_people_count", 2026).any()
    assert not default.calculate("carer_additional_person_payment", 2026).any()
    # Compare the omitted count with suppressing the payment directly.
    for person in situation["people"].values():
        person["carer_additional_person_payment"] = {2026: 0}
    zero = Simulation(situation=situation)
    for name in (
        "household_benefits",
        "gov_spending",
        "household_net_income",
        "hbai_benefits",
        "hbai_household_net_income",
        "income_tax",
        "universal_credit",
    ):
        assert (
            default.calculate(name, 2026).tobytes()
            == zero.calculate(name, 2026).tobytes()
        ), name


@pytest.mark.parametrize("enter_weeks", [False, True])
@pytest.mark.parametrize(
    "weeks, overlap",
    [
        (13, dict(age=72, state_pension=39 * 110)),
        (13, dict(age=72, state_pension=39 * 120)),
        (13, dict(maternity_allowance=20 * 194.32)),
        (2, dict(age=72, state_pension=4400)),
        (1, dict(age=72, state_pension=4495.39)),
    ],
)
def test_mover_paid_before_overlap(weeks, overlap, enter_weeks):
    duration = {"carer_additional_person_weeks": weeks} if enter_weeks else {}
    sim = household(
        1,
        country="ENGLAND",
        carer_support_payment=weeks * 86.45,
        **overlap,
        **duration,
    )
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        weeks * 10.40, abs=0.01
    )


@pytest.mark.parametrize(
    "paid, weeks",
    [(1000, 52), (1001, 52), (1002, 1002 / 86.45), (13 * 86.45, 13)],
)
def test_scottish_payment_against_reduced_annual_limit(paid, weeks):
    # £4,495.40 less £3,495.40 leaves £1,000, with £1 allowed for rounding.
    sim = household(1, age=72, state_pension=3495.40, carer_support_payment=paid)
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        weeks * 10.40, abs=0.01
    )


def test_overlap_estimate_is_per_carer():
    sim = Simulation(
        situation={
            "people": {
                name: {
                    "age": {2026: 72},
                    "state_pension": {2026: 52 * 50},
                    "carer_support_payment": {2026: paid},
                    "carer_additional_people_count": {2026: 1},
                }
                for name, paid in [("a", 13 * 36.45), ("b", 26 * 86.45)]
            },
            "benunits": {"b": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "country": {2026: "ENGLAND"}}},
        }
    )
    assert sim.calculate("carer_additional_person_payment", 2026) == pytest.approx(
        [13 * 10.40, 26 * 10.40], abs=0.01
    )


@pytest.mark.parametrize("enter_weeks", [False, True])
@pytest.mark.parametrize(
    "benefit, amount, weeks, paid, estimate",
    [
        ("esa_contrib", 40 * 95.55, 12, 12 * 86.45, 81.01),
        ("esa_contrib", 47 * 95.55, 5, 5 * 86.45, 0.55),
        (
            "jsa_contrib",
            26 * 95.55,
            26,
            26 * 86.45,
            (52 * 86.45 - 26 * 95.55) / 86.45 * 10.40,
        ),
        ("maternity_allowance", 39 * 100, 13, 13 * 86.45, 71.63),
        ("maternity_allowance", 39 * 80, 52, 52 * 86.45 - 39 * 80, 165.46),
    ],
)
def test_part_year_overlap(benefit, amount, weeks, paid, estimate, enter_weeks):
    # Without dates, divide the annual balance by £86.45 per payable week.
    inputs = {benefit: amount}
    if enter_weeks:
        inputs.update(carer_support_payment=paid, carer_additional_person_weeks=weeks)
    sim = household(1, **inputs)
    expected = weeks * 10.40 if enter_weeks else estimate
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize("enter_weeks", [False, True])
def test_mover_before_esa(enter_weeks):
    duration = {"carer_additional_person_weeks": 13} if enter_weeks else {}
    sim = household(
        1,
        country="ENGLAND",
        carer_support_payment=13 * 86.45,
        esa_contrib=30 * 95.55,
        **duration,
    )
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        135.20, abs=0.01
    )


@pytest.mark.parametrize("pension", [5, 43, 86])
def test_steady_partial_pension(pension):
    sim = household(1, age=72, state_pension=52 * pension)
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        540.80, abs=0.01
    )


@pytest.mark.parametrize(
    "overlap, expected",
    [(2247.70, 540.80), (2247.71, 2247.69 / 86.45 * 10.40)],
)
def test_non_pension_overlap_leaving_half_rate(overlap, expected):
    # Half the unreduced annual award is £2,247.70, inclusive.
    sim = household(1, maternity_allowance=overlap)
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize("weeks, expected", [(-1, 525.31), (1, 10.40)])
def test_pension_starts_after_move(weeks, expected):
    # Only the entered duration distinguishes a later pension from steady overlap.
    sim = household(
        1,
        country="ENGLAND",
        age=72,
        state_pension=51 * 86.40,
        carer_support_payment=86.45,
        carer_additional_person_weeks=weeks,
    )
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        expected, abs=0.01
    )


def test_full_pension_soon_after_a_part_year_award_begins():
    # £241.30 a week from the second of 48 award weeks. A pension of £11,341.10
    # leaves nothing if it is steady, but £86.45 was paid: one full week.
    sim = household(
        1,
        age=66,
        state_pension=47 * 241.30,
        carer_support_payment_pre_overlap=48 * 86.45,
        carer_support_payment=86.45,
    )
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        10.40, abs=0.01
    )


def test_steady_pension_all_year_beside_a_part_year_award():
    # £50 a week leaves £36.45 a week in each of the 13 award weeks.
    sim = household(
        1,
        age=72,
        state_pension=52 * 50,
        carer_support_payment_pre_overlap=13 * 86.45,
        carer_support_payment=13 * 36.45,
    )
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        135.20, abs=0.01
    )


@pytest.mark.parametrize("enter_weeks", [False, True])
@pytest.mark.parametrize(
    "benefit, amount, paid, weeks, estimate",
    [
        # 12 of the 13 weeks have ESA of £95.55, so one full week is paid.
        ("esa_contrib", 12 * 95.55, 86.45, 1, 10.40),
        # Nine weeks of ESA leave four. The model's own payment is
        # 1,123.85 - 859.95 = £263.90, 3.05 full weeks.
        ("esa_contrib", 9 * 95.55, None, 4, 263.90 / 86.45 * 10.40),
        ("jsa_contrib", 12 * 95.55, 86.45, 1, 10.40),
        ("maternity_allowance", 12 * 194.32, 86.45, 1, 10.40),
        # All 13 weeks are paid in full before another benefit starts.
        ("esa_contrib", 30 * 95.55, 13 * 86.45, 13, 135.20),
        # £40 a week throughout leaves £46.45 a week for all 13 weeks.
        ("maternity_allowance", 13 * 40, None, 13, 135.20),
        # A steady pension of £79.80 leaves £6.65 a week for all 13 weeks.
        ("state_pension", 13 * 79.80, None, 13, 135.20),
    ],
)
def test_overlap_within_a_part_year_award(
    benefit, amount, paid, weeks, estimate, enter_weeks
):
    inputs = {benefit: amount, "carer_support_payment_pre_overlap": 13 * 86.45}
    if benefit == "state_pension":
        inputs["age"] = 72
    if paid is not None:
        inputs["carer_support_payment"] = paid
    if enter_weeks:
        inputs["carer_additional_person_weeks"] = weeks
    sim = household(1, **inputs)
    expected = weeks * 10.40 if enter_weeks else estimate
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        expected, abs=0.01
    )


def two_carers(first, second=None):
    """One Scottish carer alone, or beside a carer in another household."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for name, weeks in [("a", first), ("b", second)]:
        if weeks is None:
            continue
        situation["people"][name] = {
            "age": {2026: 40},
            "care_hours": {2026: 40},
            "would_claim_carers_allowance": {2026: True},
            "carer_additional_people_count": {2026: 1},
            "carer_additional_person_weeks": weeks,
        }
        situation["benunits"][name] = {"members": [name]}
        situation["households"][name] = {
            "members": [name],
            "country": {2026: "SCOTLAND"},
        }
    sim = Simulation(situation=situation)
    return sim.calculate("carer_additional_person_payment", 2026)


def test_last_years_weeks_beside_another_households_entry():
    # Three weeks were due from 15 March to 4 April 2026. That entry carries
    # forward until somebody has weeks for 2026 (#3350), so enter them again.
    last_year = {2025: 3}
    assert two_carers(last_year)[0] == pytest.approx(3 * 10.40)
    assert two_carers(last_year, {2026: 20}) == pytest.approx([540.80, 208.00])
    for weeks in (3, 52):
        again = {2025: 3, 2026: weeks}
        assert two_carers(again)[0] == pytest.approx(weeks * 10.40)
        assert two_carers(again, {2026: 20})[0] == pytest.approx(weeks * 10.40)


@pytest.mark.parametrize(
    "weeks, inputs, omitted, entered",
    [
        # Care of the second person began in the last week, or lasted all year.
        (1, {}, 540.80, 10.40),
        (52, {}, 540.80, 540.80),
        # £4,455.36 is 51 weeks at £87.36, or 52 weeks at £85.68.
        (1, dict(age=69, state_pension=51 * 87.36), 540.80, 10.40),
        (52, dict(age=69, state_pension=52 * 85.68), 540.80, 540.80),
        # £4,420 is 50 weeks at £88.40, or 52 weeks at £85.
        (2, dict(age=69, state_pension=50 * 88.40), 540.80, 20.80),
        (52, dict(age=69, state_pension=52 * 85), 540.80, 540.80),
        # £7,800 is £150 a week, or more than £204 in 27 of the weeks.
        (25, dict(employment_income=7800), 540.80, 260.00),
        (52, dict(employment_income=52 * 150), 540.80, 540.80),
    ],
)
def test_part_year_and_full_year_twins(weeks, inputs, omitted, entered):
    # Each pair enters the same amounts. Without weeks both get the full year.
    for duration, expected in [(-1, omitted), (weeks, entered)]:
        sim = household(1, carer_additional_person_weeks=duration, **inputs)
        assert sim.calculate("carer_additional_person_payment", 2026)[
            0
        ] == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "award, pension, paid, expected",
    [
        # £241.30 a week from the second of the last 13 weeks of the year.
        (13, 12 * 241.30, 86.45, 10.40),
        # The same total all year is £55.68 a week, which leaves £399.95.
        (13, 12 * 241.30, 13 * (86.45 - 12 * 241.30 / 52), 135.20),
        # £216.46 a week from the third of the last 20 weeks.
        (20, 18 * 216.46, 2 * 86.45, 20.80),
        # £50 a week in the last eight of 13 weeks leaves something in each.
        (13, 8 * 50, 13 * 86.45 - 8 * 50, 135.20),
    ],
)
def test_payment_shows_when_a_pension_started(award, pension, paid, expected):
    sim = household(
        1,
        age=72,
        state_pension=pension,
        carer_support_payment_pre_overlap=award * 86.45,
        carer_support_payment=paid,
    )
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize(
    "pension, weeks",
    [
        (52 * 83.98, 35),  # 35 payable weeks beside a steady pension.
        (34 * 128.44, 1),  # One week, then a pension after the move.
    ],
)
def test_mover_twins_with_a_pension(pension, weeks):
    # Both enter a pension of £4,366.96 and a payment of £86.45.
    for duration, expected in [(-1, 364.00), (weeks, weeks * 10.40)]:
        sim = household(
            1,
            country="ENGLAND",
            age=72,
            state_pension=pension,
            carer_support_payment=86.45,
            carer_additional_person_weeks=duration,
        )
        assert sim.calculate("carer_additional_person_payment", 2026)[
            0
        ] == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "weekly, pension_weeks, expected",
    [
        # Paid all year: nothing is left at £86.45 a week, a penny at £86.44.
        (188.15, 52, 0),
        (86.45, 52, 0),
        (86.44, 52, 540.80),
        (50, 52, 540.80),
        # Paid for 24 weeks: at £86.45 or more only the other 28 count.
        (188.15, 24, 28 * 10.40),
        (86.45, 24, 28 * 10.40),
        (86.44, 24, 540.80),
        (50, 24, 540.80),
        # No weeks at all, and one week short of the year.
        (188.15, 0, 540.80),
        (188.15, 51, 10.40),
    ],
)
def test_war_widows_pension(weekly, pension_weeks, expected):
    # Reg 14B(1)(a) needs a week in which Carer Support Payment is payable, and
    # reg 16(2)(b) makes it £0 where the pension is £86.45 or more.
    sim = household(
        1,
        war_widows_pension=weekly * pension_weeks,
        war_widows_pension_weeks=pension_weeks,
    )
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        expected, abs=0.01
    )
    # The supplement is due in the same weeks (reg 14A).
    assert sim.calculate("scottish_carer_supplement", 2026)[0] == pytest.approx(
        expected / 10.40 * 11.70, abs=0.01
    )


@pytest.mark.parametrize(
    "inputs, expected",
    [
        # £30 of each pension leaves £26.45 a week all year.
        (dict(age=72, state_pension=52 * 30, war_widows_pension=52 * 30), 540.80),
        # £30 and £56.45 leave nothing, and £56.44 leaves a penny a week.
        (dict(age=72, state_pension=52 * 30, war_widows_pension=52 * 56.45), 0),
        (dict(age=72, state_pension=52 * 30, war_widows_pension=52 * 56.44), 540.80),
        # Beside £30 of State Pension, £60 a week for 24 weeks leaves 28 weeks.
        (
            dict(
                age=72,
                state_pension=52 * 30,
                war_widows_pension=24 * 60,
                war_widows_pension_weeks=24,
            ),
            28 * 10.40,
        ),
        # Thirteen award weeks beside £45.07 a week all year.
        (
            dict(
                carer_support_payment_pre_overlap=13 * 86.45,
                war_widows_pension=52 * 45.07,
            ),
            13 * 10.40,
        ),
        # A mover who has 13 weeks of £36.45 beside £50 a week all year.
        (
            dict(
                country="ENGLAND",
                carer_support_payment=13 * 36.45,
                war_widows_pension=52 * 50,
            ),
            13 * 10.40,
        ),
        # The payment entered shows one week, whatever the pension would leave.
        (
            dict(
                carer_support_payment=86.45,
                war_widows_pension=51 * 188.15,
                war_widows_pension_weeks=51,
            ),
            10.40,
        ),
        # Weeks entered for the care come first.
        (
            dict(
                war_widows_pension=24 * 188.15,
                war_widows_pension_weeks=24,
                carer_additional_person_weeks=5,
            ),
            5 * 10.40,
        ),
    ],
)
def test_war_widows_pension_beside_other_facts(inputs, expected):
    sim = household(1, **inputs)
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        expected, abs=0.01
    )


def test_war_widows_pension_is_per_carer():
    # One has the pension for 24 weeks, one all year, one not at all.
    pensions = [(24 * 188.15, 24), (52 * 50, 52), (0, 52)]
    names = ["a", "b", "c"]
    sim = Simulation(
        situation={
            "people": {
                name: {
                    "age": {2026: 50},
                    "care_hours": {2026: 40},
                    "would_claim_carers_allowance": {2026: True},
                    "war_widows_pension": {2026: amount},
                    "war_widows_pension_weeks": {2026: weeks},
                    "carer_additional_people_count": {2026: 1},
                }
                for name, (amount, weeks) in zip(names, pensions)
            },
            "benunits": {f"b{name}": {"members": [name]} for name in names},
            "households": {"h": {"members": names, "country": {2026: "SCOTLAND"}}},
        }
    )
    assert sim.calculate("carer_additional_person_payment", 2026) == pytest.approx(
        [28 * 10.40, 540.80, 540.80], abs=0.01
    )


@pytest.mark.parametrize("weeks, expected", [(-1, 208.00), (5, 52.00)])
def test_pension_within_a_part_year_award_without_the_payment(weeks, expected):
    # Twenty award weeks, with £100 a week of pension from the sixth. The model
    # nets annual amounts, which also fit £75 a week throughout, so only the
    # weeks entered show that five were payable.
    sim = household(
        1,
        age=72,
        state_pension=15 * 100,
        carer_support_payment_pre_overlap=20 * 86.45,
        carer_additional_person_weeks=weeks,
    )
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        expected, abs=0.01
    )
