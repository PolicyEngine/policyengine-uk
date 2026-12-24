"""Synthetic checks on the public monthly UC first-reclaim outputs."""

from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from policyengine_core.periods import period
from policyengine_core.simulations import SimulationBuilder

from policyengine_uk import CountryTaxBenefitSystem, Simulation


OUTPUTS = (
    "uc_first_reclaim_supported",
    "uc_first_reclaim_surplus",
    "uc_first_reclaim_pre_benefit_cap",
)
MID_MONTH = "month:2022-07-15"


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


def _situation(*histories):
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
    return {"people": people, "benunits": families, "households": homes}


def _simulate(*histories):
    return Simulation(situation=_situation(*histories))


def _assert_july(sim, supported, surplus, award):
    flags, carry, payable = [
        sim.calculate(name, "2022-07").tolist() for name in OUTPUTS
    ]
    assert flags == supported
    assert carry == pytest.approx(surplus, abs=0.001)
    assert payable == pytest.approx(award, abs=0.001)


def test_annual_facts_cannot_change_a_declared_claim():
    # Core fills the facts one household omits with defaults when another
    # supplies them, so each claim rests on its own declared stages.
    situation = _situation(*[_history() for _ in range(5)], {})
    families, homes = situation["benunits"], situation["households"]
    families["family1"]["relation_type"] = {"2022": "SINGLE"}
    situation["people"]["adult2"]["is_uc_claimant"] = {"2022": True}
    families["family3"]["benunit_region"] = {"2022": "SCOTLAND"}
    homes["home4"]["region"] = {"year:2022": "WALES"}
    _assert_july(
        Simulation(situation=situation),
        [True] * 5 + [False],
        [391.07] * 5 + [0],
        [119.82] * 5 + [0],
    )


@pytest.mark.parametrize("month", ["2022-06", "2022-07"])
def test_any_other_claimant_or_place_is_declared_other(month):
    other = _history()
    other["uc_reclaim_stage"][month] = "OTHER"
    _assert_july(_simulate(other, _history()), [False, True], [0, 391.07], [0, 119.82])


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
        # The 2021 to 2026 determinations run to 31 March 2027.
        ("2021-02", "2021-03", False),
        ("2021-03", "2021-04", True),
        ("2022-02", "2022-03", True),
        ("2022-03", "2022-04", True),
        ("2023-02", "2023-03", True),
        ("2023-03", "2023-04", True),
        ("2024-03", "2024-04", True),
        ("2025-03", "2025-04", True),
        ("2026-03", "2026-04", True),
        ("2027-02", "2027-03", True),
        ("2027-03", "2027-04", False),
        # The taper changed on 24 November 2021.
        ("2021-09", "2021-10", True),
        ("2021-10", "2021-11", False),
        ("2021-11", "2021-12", False),
        ("2021-12", "2022-01", True),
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
    with pytest.raises(ValueError, match="one calendar month"):
        _simulate(row)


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


def _core_simulation():
    return SimulationBuilder().build_from_dict(
        CountryTaxBenefitSystem(), _situation(_history())
    )


def test_mid_month_formulas_do_not_read_july_inputs():
    # Exercise each formula even when Core would return the cached month
    # or skip the amount formula because of its defined_for mask.
    sim = _core_simulation()
    _assert_july(sim, [True], [391.07], [119.82])
    system = sim.tax_benefit_system
    mid = period(MID_MONTH)
    results = []
    for name in OUTPUTS:
        formula = system.get_variable(name).get_formula(mid)
        results.append(
            formula(sim.get_variable_population(name), mid, system.parameters)[0]
        )
    assert results == [False, 0, 0]


def test_core_builder_fresh_mid_month_calculation():
    # Core rejects storage even when the formula produced a zero.
    sim = _core_simulation()
    for name in OUTPUTS:
        with pytest.raises(ValueError, match="anchored mid-month"):
            sim.calculate(name, MID_MONTH)
    _assert_july(sim, [True], [391.07], [119.82])


@pytest.mark.parametrize("method", ["calculate", "calculate_add"])
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "Core 3.43.0 simulations/simulation.py:2480 reads July's cache key "
        "and line 2986 subdivides sums from the first of July."
    ),
)
def test_core_mid_month_calculation_after_july(method):
    sim = _core_simulation()
    for name in OUTPUTS:
        sim.calculate(name, "2022-07")
    calculate = getattr(sim, method)
    results = [calculate(name, MID_MONTH)[0] for name in OUTPUTS]
    assert results == [False, 0, 0]


MIDS = pytest.mark.parametrize(
    "mid", [MID_MONTH, period(MID_MONTH)], ids=["string", "period"]
)


@MIDS
def test_mid_month_get_array_cannot_return_july(mid):
    sim = _simulate(_history())
    names = ("uc_reclaim_earnings", *OUTPUTS)
    for calculated in (False, True):
        if calculated:
            _assert_july(sim, [True], [391.07], [119.82])
            assert sim.get_array("uc_first_reclaim_supported", "2022-07").all()
        assert sim.get_array("uc_reclaim_earnings", "2022-07")[0] == 0
        for name in names:
            with pytest.raises(ValueError, match="one calendar month"):
                sim.get_array(name, mid)


@MIDS
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "Core 3.43.0 simulations/simulation.py:3433 reads the monthly key "
        "from data_storage/in_memory_storage.py:207 without a formula."
    ),
)
def test_core_mid_month_get_array_cannot_return_july(mid):
    assert _core_simulation().get_array("uc_reclaim_earnings", mid) is None


@pytest.mark.parametrize("route", ["axis", "scalar"])
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "Core 3.43.0 simulations/simulation_builder.py:618 drops the day "
        "from the default before an axis or an undated amount uses it."
    ),
)
def test_core_mid_month_default_cannot_supply_july(route):
    builder = SimulationBuilder()
    builder.set_default_period(MID_MONTH)
    history = _history()
    earnings = history["uc_reclaim_earnings"]
    del earnings["2022-07"]
    if route == "scalar":
        history["uc_reclaim_earnings"] = 0
    situation = _situation(history)
    if route == "axis":
        situation["axes"] = [
            [dict(name="uc_reclaim_earnings", min=0, max=500, count=2)]
        ]
    sim = builder.build_from_dict(CountryTaxBenefitSystem(), situation)
    if route == "scalar":
        sim.set_input("uc_reclaim_earnings", "2022-06", [earnings["2022-06"]])
    assert not sim.calculate("uc_first_reclaim_supported", "2022-07").any()


@pytest.mark.parametrize("value", [0, 500, None])
@pytest.mark.parametrize("key", ["month:2022-07-01", "month:2022-07"])
@pytest.mark.parametrize(
    "route", ["family", "flat", "axis", "default", "data frame", "set_input"]
)
def test_a_month_has_one_spelling(route, key, value):
    # Core keeps inputs under the text supplied, so one household's second
    # spelling could replace another household's amount.
    name = "uc_reclaim_earnings"
    history = _history()
    history[name][key] = value
    with pytest.raises(ValueError, match=f"as '2022-07', not '{key}'"):
        if route == "family":
            _simulate(_history(), history)
        elif route == "flat":
            Simulation(situation=history)
        elif route == "axis":
            situation = _situation(_history())
            situation["axes"] = [[dict(name=name, period=key, min=0, max=1, count=2)]]
            Simulation(situation=situation)
        elif route == "default":
            builder = SimulationBuilder()
            builder.default_period = key
            history[name] = value
            builder.build_from_dict(
                CountryTaxBenefitSystem(), _situation(_history(), history)
            )
        elif route == "data frame":
            ids = {
                f"{column}__2022": [1]
                for column in (
                    "person_id",
                    "benunit_id",
                    "household_id",
                    "person_benunit_id",
                    "person_household_id",
                )
            }
            Simulation(dataset=pd.DataFrame({**ids, f"{name}__{key}": [value]}))
        else:
            _simulate(_history()).set_input(name, key, [value])


def test_amounts_and_stages_survive_the_flat_route():
    _assert_july(Simulation(situation=_history()), [True], [391.07], [119.82])


@pytest.mark.parametrize(
    "taper,june,supported,surplus,award",
    [
        # £334.91 / .45 = £744.24. £3,500 - £744.24 - £2,500 = £255.76.
        # £334.91 - round_half_up(£255.76 x .45) = £219.82.
        (0.45, 3_500, True, 255.76, 219.82),
        # 0.55 - 0.10 is 0.45000000000000007.
        (0.55 - 0.10, 3_500, True, 255.76, 219.82),
        # £334.91 x 3 = £1,004.73. £4,000 - £1,004.73 - £2,500 = £495.27.
        # £334.91 - £495.27 / 3 = £169.82.
        (1 / 3, 4_000, True, 495.27, 169.82),
        # £334.91 / .6666667 = £502.36497, so £502.36. The surplus is £497.64
        # and July loses £331.76. Two thirds would give £497.63 and £3.16.
        (0.6666667, 3_500, True, 497.64, 3.15),
        # Earnings never end an award without a taper.
        (0, 3_500, False, 0, 0),
    ],
)
def test_taper_reform(taper, june, supported, surplus, award):
    path = "gov.dwp.universal_credit.means_test.reduction_rate"
    sim = Simulation(
        situation=_situation(_history(june=june)),
        reform={path: {"2022-01-01.2023-12-31": taper}},
    )
    _assert_july(sim, [supported], [surplus], [award])


@pytest.mark.parametrize(
    "key,taper,supported,surplus,award",
    [
        # June's 55% still leaves £391.07. Without a taper July pays in full.
        ("2022-07-01.2022-07-31", 0, True, 391.07, 334.91),
        # Earnings couldn't have ended June's award.
        ("2022-06-01.2022-06-30", 0, False, 0, 0),
        # 45% in June leaves £255.76, and July takes 55% of it, £140.67.
        ("2022-06-01.2022-06-30", 0.45, True, 255.76, 194.24),
        # A one-month key changes the annual rate for that month alone.
        ("2022-07", 0, True, 391.07, 334.91),
        ("2022-08-01.2100-12-31", 0, True, 391.07, 119.82),
    ],
)
def test_each_assessment_uses_its_own_months_taper(
    key, taper, supported, surplus, award
):
    path = "gov.dwp.universal_credit.means_test.reduction_rate"
    reformed = Simulation(situation=_situation(_history()), reform={path: {key: taper}})
    _assert_july(reformed, [supported], [surplus], [award])
    # The annual award keeps its own convention: the rate on 30 April.
    annual = "universal_credit_pre_benefit_cap"
    assert reformed.calculate(annual, 2022) == _simulate(_history()).calculate(
        annual, 2022
    )


def test_next_years_taper_leaves_this_years_winter_claims_alone():
    path = "gov.dwp.universal_credit.means_test.reduction_rate"
    winter = {
        name: {"2023-01": values["2022-06"], "2023-02": values["2022-07"]}
        for name, values in _history().items()
    }
    sim = Simulation(
        situation=_situation(winter), reform={path: {"2023-04-06.2100-12-31": 0.2}}
    )
    assert sim.calculate("uc_first_reclaim_surplus", "2023-02")[0] == pytest.approx(
        391.07, abs=0.001
    )
    award = sim.calculate("uc_first_reclaim_pre_benefit_cap", "2023-02")[0]
    assert award == pytest.approx(119.82, abs=0.001)


def test_extreme_amounts_cannot_overflow():
    # A 0.999999 taper on £100 billion must exhaust the award.
    path = "gov.dwp.universal_credit.means_test.reduction_rate"
    sim = Simulation(
        situation=_situation(*[_history(july=pay) for pay in (1e11, 1e300)]),
        reform={path: {"2022-01-01.2023-12-31": 0.999999}},
    )
    award = sim.calculate("uc_first_reclaim_pre_benefit_cap", "2022-07")
    assert sim.calculate("uc_first_reclaim_supported", "2022-07").all()
    np.testing.assert_array_equal(award, 0)


def test_disregard_uses_new_claim_month_only():
    path = "gov.dwp.universal_credit.means_test.surplus_earnings_disregard"
    baseline = _simulate(_history())
    parameter = baseline.tax_benefit_system.parameters.get_child(path)
    # April 2021 to March 2027.
    for offset in range(72):
        assert parameter(period("2021-04").offset(offset).start) == 2_500

    sim = Simulation(
        situation=_situation(_history()),
        reform={path: {"2022-07-01.2022-07-31": 300}},
    )
    parameter = sim.tax_benefit_system.parameters.get_child(path)
    monthly = [parameter(f"2022-{month:02}-01") for month in (6, 7, 8)]
    # £3,500 - £608.93 - £300 = £2,591.07, exhausting July's award.
    _assert_july(sim, [True], [2591.07], [0])
    assert monthly == [2_500, 300, 2_500]


def test_mid_month_sum_cannot_be_rounded_to_the_first_of_the_month():
    sim = _simulate(_history())
    with pytest.raises(ValueError, match="one calendar month"):
        sim.calculate_add("uc_first_reclaim_surplus", "month:2022-07-15")


@pytest.mark.parametrize("months_first", [True, False])
@pytest.mark.parametrize("claims", [("12",), ("07", "12")])
@pytest.mark.parametrize(
    "span", ["2026", 2026, period("2026"), "month:2026-07:6", "day:2026-12-01:1"]
)
def test_only_one_month_can_be_read(span, claims, months_first):
    # Core answers a year with December's decision, or the sum of the awards.
    history = {name: {} for name in _history()}
    for claim in claims:
        for name, values in _history().items():
            history[name][f"2026-{int(claim) - 1:02}"] = values["2022-06"]
            history[name][f"2026-{claim}"] = values["2022-07"]
    sim = _simulate(history)

    def read_months():
        for claim in claims:
            assert sim.calculate(OUTPUTS[0], f"2026-{claim}").all()

    if months_first:
        read_months()
    for name in OUTPUTS:
        for read in (sim.calculate, sim.calculate_add):
            with pytest.raises(ValueError, match="one calendar month"):
                read(name, span)
    read_months()
    # The annual award still answers for the year.
    assert sim.calculate("universal_credit", 2026).shape == (1,)


@pytest.mark.parametrize("calendar_first", [True, False])
def test_mid_month_lookup_cannot_share_calendar_month_results(calendar_first):
    sim = _simulate(_history())
    for calendar in (calendar_first, not calendar_first):
        if calendar:
            _assert_july(sim, [True], [391.07], [119.82])
        else:
            for name in OUTPUTS:
                with pytest.raises(ValueError, match="one calendar month"):
                    sim.calculate(name, MID_MONTH)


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
