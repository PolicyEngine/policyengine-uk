"""Synthetic checks on the public monthly UC first-reclaim outputs."""

from decimal import ROUND_HALF_UP, Decimal

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation


def _history(may=0, june=3500, july=0):
    return {
        "uc_reclaim_earnings": {"2022-05": may, "2022-06": june, "2022-07": july},
        "uc_reclaim_maximum_amount": {"2022-06": 334.91, "2022-07": 334.91},
        "uc_reclaim_work_allowance": {"2022-06": 0, "2022-07": 0},
        "uc_reclaim_unearned_income": {"2022-06": 0, "2022-07": 0},
        "uc_reclaim_minimum_income_floor": {"2022-06": 0, "2022-07": 0},
        "uc_reclaim_stage": {
            "2022-06": "ENDED_ON_EARNINGS",
            "2022-07": "FIRST_RECLAIM",
        },
    }


def _simulate(*histories):
    people, families, homes = {}, {}, {}
    for i, history in enumerate(histories):
        adult = f"adult{i}"
        people[adult] = {"age": {"2022": 30}}
        homes[f"home{i}"] = {"members": [adult]}
        families[f"family{i}"] = {
            "members": [adult],
            "is_uc_eligible": {"2022": True},
            "claims_universal_credit": {"2022": True},
            "uc_maximum_amount": {"2022": 4018.92},
            "uc_unearned_income": {"2022": 0},
            "forgoes_universal_credit_for_tax_free_childcare": {"2022": False},
            "uc_earned_income": {"2022": 3500},
            **history,
        }
    return Simulation(
        situation={"people": people, "benunits": families, "households": homes}
    )


def test_same_annual_total_different_july_claims():
    # May+June = £3,500 in both. Only June feeds the first July reclaim.
    # Reg 54A(6): £334.91 / .55 + £2,500 -> £3,108.93.
    # £334.91 - round_half_up(£391.07 * .55) = £119.82.
    sim = _simulate(_history(), _history(500, 3000), {})
    assert sim.calculate("uc_first_reclaim_supported", "2022-07").tolist() == [
        True,
        True,
        False,
    ]
    assert sim.calculate("uc_first_reclaim_surplus", "2022-07") == pytest.approx(
        [391.07, 0, 0], abs=0.001
    )
    assert sim.calculate(
        "uc_first_reclaim_pre_benefit_cap", "2022-07"
    ) == pytest.approx([119.82, 334.91, 0], abs=0.001)
    assert sim.calculate("universal_credit_pre_benefit_cap", 2022) == pytest.approx(
        [2093.92] * 3, abs=0.001
    )
    # A nil award or a successful claim cannot seed another first reclaim.
    for month in ("2022-06", "2022-08"):
        assert not sim.calculate("uc_first_reclaim_supported", month).any()
        assert not sim.calculate("uc_first_reclaim_surplus", month).any()


@pytest.mark.parametrize("month", ["2022-06", "2022-07"])
@pytest.mark.parametrize(
    "fact",
    [
        "uc_reclaim_earnings",
        "uc_reclaim_maximum_amount",
        "uc_reclaim_work_allowance",
        "uc_reclaim_unearned_income",
        "uc_reclaim_minimum_income_floor",
        "uc_reclaim_stage",
    ],
)
def test_missing_fact_does_not_mean_zero(month, fact):
    row = _history()
    del row[fact][month]
    sim = _simulate(row)
    assert not sim.calculate("uc_first_reclaim_supported", "2022-07")[0]


@pytest.mark.parametrize("month", ["2022-06", "2022-07"])
def test_exclusions_in_either_month_prevent_a_decision(month):
    unearned, floor = _history(), _history()
    unearned["uc_reclaim_unearned_income"][month] = 100
    floor["uc_reclaim_minimum_income_floor"][month] = 1_000
    sim = _simulate(unearned, floor, _history())
    assert sim.calculate("uc_first_reclaim_supported", "2022-07").tolist() == [
        False,
        False,
        True,
    ]
    for name in ("uc_first_reclaim_surplus", "uc_first_reclaim_pre_benefit_cap"):
        assert not sim.calculate(name, "2022-07")[:2].any()


def test_annual_inputs_cannot_establish_the_monthly_exclusions():
    history = _history()
    del (
        history["uc_reclaim_unearned_income"],
        history["uc_reclaim_minimum_income_floor"],
    )
    sim = _simulate(history, history, history)
    sim.set_input("uc_unearned_income", 2022, [1_200, 0, 0])
    sim.set_input("uc_mif_applies", 2022, [False, True, False])
    sim.set_input("uc_minimum_income_floor", 2022, [0, 12_000, 0])
    assert not sim.calculate("uc_first_reclaim_supported", "2022-07").any()


def test_single_occupant_must_be_a_gb_claimant_in_both_years():
    row = {
        name: {"2022-12": values["2022-06"], "2023-01": values["2022-07"]}
        for name, values in _history().items()
    }
    sim = _simulate(row, row, row, row)
    sim.set_input("country", 2022, ["NORTHERN_IRELAND", "WALES", "WALES", "WALES"])
    sim.set_input("country", 2023, ["SCOTLAND", "UNKNOWN", "SCOTLAND", "SCOTLAND"])
    sim.set_input("is_uc_claimant", 2022, [True, True, False, True])
    sim.set_input("is_uc_claimant", 2023, [True] * 4)
    assert sim.calculate("uc_first_reclaim_supported", "2023-01").tolist() == [
        False,
        False,
        False,
        True,
    ]


def test_zero_earnings_surviving_old_award_wrong_cause_and_ineligible_reclaim():
    other_cause = _history()
    other_cause["uc_reclaim_stage"]["2022-06"] = "OTHER"
    ineligible = _history()
    ineligible["uc_reclaim_stage"]["2022-07"] = "OTHER"
    sim = _simulate(_history(june=0), _history(june=500), other_cause, ineligible)
    assert not sim.calculate("uc_first_reclaim_supported", "2022-07").any()
    assert not sim.calculate("uc_first_reclaim_surplus", "2022-07").any()


@pytest.mark.parametrize(
    "prior,current,expected",
    [
        ("2022-03", "2022-04", True),
        ("2023-02", "2023-03", True),
        ("2022-02", "2022-03", False),
        ("2023-03", "2023-04", False),
        ("2022-05", "2022-07", False),  # non-consecutive
        ("2022-02", "2022-09", False),  # over six months
    ],
)
def test_claim_window(prior, current, expected):
    row = {
        name: {prior: values["2022-06"], current: values["2022-07"]}
        for name, values in _history().items()
    }
    assert (
        bool(_simulate(row).calculate("uc_first_reclaim_supported", current)[0])
        == expected
    )


@settings(max_examples=10, deadline=None, derandomize=True)
@given(st.integers(0, 100_000), st.integers(0, 60_000))
def test_only_the_excess_carries_and_the_new_award_cannot_increase(extra, current):
    # DWP 2022/23 standard allowance and SI 2021/1283 reg 2.
    # Vary the excess in pennies. Compare the claim with Decimal arithmetic.
    june = 310893 + extra
    sim = _simulate(
        *[
            _history(june=amount / 100, july=current / 100)
            for amount in (june, june + 1)
        ]
    )
    surplus = sim.calculate("uc_first_reclaim_surplus", "2022-07")
    award = sim.calculate("uc_first_reclaim_pre_benefit_cap", "2022-07")
    assert surplus == pytest.approx([extra / 100, (extra + 1) / 100], abs=0.001)
    assert 0 <= award[1] <= award[0] <= 334.911
    deduction = (Decimal(extra + current) * Decimal("0.55")).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    assert award[0] == pytest.approx(max(0, 33491 - int(deduction)) / 100, abs=0.001)


def test_round_half_penny_up_and_do_not_reuse_carry():
    row = _history(june=3109.23)  # 30p x 55% = 16.5p, round to 17p.
    for values in row.values():
        values["2022-08"] = values["2022-07"]
    sim = _simulate(row)
    assert sim.calculate("uc_first_reclaim_pre_benefit_cap", "2022-07")[
        0
    ] == pytest.approx(334.74, abs=0.001)
    assert not sim.calculate("uc_first_reclaim_supported", "2022-08")[0]


@pytest.mark.parametrize("span", ["2022", "month:2022-06:2"])
@pytest.mark.parametrize(
    "fact,amount",
    [
        ("uc_reclaim_earnings", 42_000),
        ("uc_reclaim_work_allowance", 0),
        ("uc_reclaim_maximum_amount", 4018.92),
        ("uc_reclaim_stage", "FIRST_RECLAIM"),
    ],
)
def test_only_single_month_inputs_can_supply_a_claim(span, fact, amount):
    row = _history()
    row[fact] = {span: amount}
    if span == "2022":
        with pytest.raises(ValueError, match="one calendar month"):
            _simulate(row)
    else:
        # A multi-month period key must not satisfy either monthly read.
        sim = _simulate(row)
        assert not sim.calculate("uc_first_reclaim_supported", "2022-07")[0]
        assert not sim.calculate("uc_first_reclaim_surplus", "2022-07")[0]


def test_mid_month_history_is_rejected_before_building_the_simulation():
    history = {
        name: {
            "month:2022-06-15": values["2022-06"],
            "month:2022-07-15": values["2022-07"],
        }
        for name, values in _history().items()
    }
    with pytest.raises(ValueError, match="one calendar month"):
        _simulate(history)


def test_mid_month_axis_cannot_supply_an_assessment():
    axis = dict(
        name="uc_reclaim_earnings", period="month:2022-07-15", min=0, max=500, count=2
    )
    with pytest.raises(ValueError, match="one calendar month"):
        Simulation(situation={"people": {"adult": {}}, "axes": [[axis]]})


def test_mid_month_sum_cannot_be_rounded_to_the_first_of_the_month():
    sim = _simulate(_history())
    with pytest.raises(ValueError, match="one calendar month"):
        sim.calculate_add("uc_first_reclaim_surplus", "month:2022-07-15")


@pytest.mark.parametrize("calendar_first", [True, False])
def test_mid_month_lookup_cannot_share_calendar_month_results(calendar_first):
    sim = _simulate(_history())
    variables = (
        "uc_first_reclaim_supported",
        "uc_first_reclaim_surplus",
        "uc_first_reclaim_pre_benefit_cap",
    )
    for calendar in (calendar_first, not calendar_first):
        if calendar:
            results = [sim.calculate(name, "2022-07")[0] for name in variables]
            assert results == pytest.approx([True, 391.07, 119.82], abs=0.001)
        else:
            for name in variables:
                with pytest.raises(ValueError, match="one calendar month"):
                    sim.calculate(name, "month:2022-07-15")


@pytest.mark.parametrize("route", ["flat", "set_input"])
def test_mid_month_writes_cannot_replace_calendar_month_facts(route):
    name = "uc_reclaim_earnings"
    period = "month:2022-07-15"
    sim = _simulate(_history())
    with pytest.raises(ValueError, match="one calendar month"):
        if route == "flat":
            Simulation(situation={name: {period: 500}})
        else:
            sim.set_input(name, period, [500])
    assert sim.calculate(name, "2022-07")[0] == 0


def test_first_reclaim_at_nil_point_and_just_below():
    # £608.92 × .55 rounds to £334.91. £608.91 × .55 leaves a penny.
    sim = _simulate(_history(june=608.92), _history(june=608.91))
    assert sim.calculate("uc_first_reclaim_supported", "2022-07").tolist() == [
        True,
        False,
    ]
    assert sim.calculate("uc_first_reclaim_surplus", "2022-07").tolist() == [0, 0]
    assert sim.calculate("uc_first_reclaim_pre_benefit_cap", "2022-07")[
        0
    ] == pytest.approx(334.91, abs=0.001)
