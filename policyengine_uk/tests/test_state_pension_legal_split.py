"""Check how Microcosm's data-year split flows through State Pension."""

import warnings

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from policyengine_core.parameters.parameter_scale_bracket import ParameterScaleBracket
from policyengine_core.periods import period as period_
from policyengine_core.reforms import Reform

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset
from policyengine_uk.model_api import YEAR, Person, Scenario, Variable
from policyengine_uk.system import system
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.utils.state_pension import (
    StatePensionSplitIgnoredWarning,
    _type_rule_classes,
    type_follows_current_law,
)
from policyengine_uk.utils.subsample import subsample_dataset
from policyengine_uk.utils.supplied_inputs import redefines
from policyengine_uk.tests.test_state_pension_components import (
    AGE_ADDITION,
    AGE_ADDITION_WEEKLY,
    BSP,
    COMPONENTS,
    DATA_YEAR,
    FLOAT32,
    NSP,
    PEOPLE,
    PROPERTY_SETTINGS,
    WEEKS_IN_YEAR,
    by_type,
    calculate,
    data_year_net_weekly,
    flat_rates,
    net_weekly,
    projected_simulation,
    receives_age_addition,
    situation,
    stored_weekly,
    year_dataset,
)

FLAT_SHARE = "state_pension_flat_share"
ADDON_WEEKLY = "state_pension_addon_weekly_base"
AGE_ADDITION_VARIABLE = "state_pension_age_addition"
CPI_INDEX = "gov.economic_assumptions.indices.september_cpi_uprating"
MALE_PENSION_AGE = "gov.dwp.state_pension.age.male.age"
NSP_ACTIVE = "gov.dwp.state_pension.new_state_pension.active"
FLOAT32_TINY = np.finfo(np.float32).smallest_subnormal
TOTALS = (
    "state_pension",
    "overlapping_state_pension",
    "carer_support_payment_overlapping_state_pension",
    "carers_allowance",
    "carer_support_payment",
)
YEARS = range(DATA_YEAR, 2041)


def pensioner(age, weekly, male=True):
    return {"age": age, "male": male, "months": 3, "weekly": weekly}


RETYPED = [pensioner(75, 200), pensioner(72, 240, False), pensioner(66, 230)]
UNCHANGED = [pensioner(85, 250), pensioner(70, 240)]
LEGACY_RECORDS = RETYPED + UNCHANGED + [pensioner(60, 230), pensioner(85, 0.1)]


def split_inputs(weekly, types, fraction, year=DATA_YEAR):
    """Set the full-rate-linked part to a fraction of its feasible maximum."""
    rates = system.parameters.gov.dwp.state_pension
    caps = by_type(
        np.asarray(types),
        rates.basic_state_pension.amount(year),
        rates.new_state_pension.amount(year),
    )
    flat = fraction * np.minimum(weekly, caps)
    return {
        FLAT_SHARE: flat / np.where(caps > 0, caps, 1),
        ADDON_WEEKLY: weekly - flat,
    }


def split_for_records(people, types, fraction=0.5, year=DATA_YEAR):
    weekly = np.array([net_weekly(person, kind) for person, kind in zip(people, types)])
    return split_inputs(weekly, types, fraction, year)


def cpi_ratio(sim, year, data_year=DATA_YEAR):
    index = sim.tax_benefit_system.parameters.gov.economic_assumptions.indices
    return index.september_cpi_uprating(year) / index.september_cpi_uprating(data_year)


def parts(sim, year):
    return np.stack(
        [
            calculate(sim, variable, year)
            for variable in COMPONENTS + [AGE_ADDITION_VARIABLE]
        ]
    )


def legacy_components(sim, year):
    """The cap split as the starting commit worked it out, in float32.

    It used the period's type and divided the float32 weekly report by each
    type's scalar data-year rate, which keeps a float32 quotient, then worked
    in float64; the model stores each component in float32.
    """
    types = calculate(sim, "state_pension_type", year)
    over_spa = calculate(sim, "is_SP_age", year)
    rates = flat_rates(sim, year)
    original = flat_rates(sim.baseline, DATA_YEAR)
    weekly = (
        calculate(sim, "state_pension_reported_excluding_age_addition", DATA_YEAR)
        / WEEKS_IN_YEAR
    )
    assert weekly.dtype == np.float32
    flat = []
    for kind in ("BASIC", "NEW"):
        cap = original[kind]
        share = np.divide(
            np.minimum(weekly, cap),
            cap,
            out=np.zeros_like(weekly, dtype=float),
            where=cap > 0,
        )
        flat.append(np.where(types == kind, share * rates[kind], 0) * WEEKS_IN_YEAR)
    caps = by_type(types, original["BASIC"], original["NEW"])
    addon = np.where(types != "NONE", np.maximum(weekly - caps, 0), 0)
    additional = over_spa * addon * cpi_ratio(sim, year) * WEEKS_IN_YEAR
    return np.stack([*flat, additional]).astype(np.float32)


def test_data_year_totals_and_carer_payments_are_invariant():
    year = 2025
    people = [
        pensioner(85, 40),
        pensioner(85, 40),
        pensioner(70, 50),
        pensioner(60, 45),
        pensioner(85, 0.1),
    ]
    types = ["BASIC", "BASIC", "NEW", "NONE", "BASIC"]
    shared = {"care_hours": 35, "would_claim_carers_allowance": True}

    def build(inputs):
        dataset = year_dataset(people, year, person_inputs={**shared, **inputs})
        dataset.household = dataset.household.assign(
            region=["LONDON", "SCOTLAND", "LONDON", "SCOTLAND", "LONDON"]
        )
        return Microsimulation(dataset=dataset)

    baseline = build({})
    supplied = build(split_for_records(people, types, year=year))
    assert calculate(supplied, "state_pension_type", year).tolist() == types
    assert calculate(baseline, "carers_allowance", year)[0] > 0
    assert calculate(baseline, "carer_support_payment", year)[1] > 0
    for variable in TOTALS:
        np.testing.assert_array_equal(
            calculate(supplied, variable, year),
            calculate(baseline, variable, year),
            err_msg=variable,
        )

    basic, new, addon, age_addition = parts(supplied, year)
    assert basic[0] < parts(baseline, year)[0, 0]
    assert new[2] < parts(baseline, year)[1, 2]
    assert (addon[:3] > 0).all()
    total = basic + new + addon + age_addition
    reported = np.array([person["weekly"] for person in people]) * WEEKS_IN_YEAR
    full_record = (np.array(types) != "NONE") & (reported >= AGE_ADDITION)
    np.testing.assert_allclose(total[full_record], reported[full_record], **FLOAT32)
    assert total[3] == 0
    assert calculate(supplied, FLAT_SHARE, year)[3] == 0
    assert calculate(supplied, ADDON_WEEKLY, year)[3] == people[3]["weekly"]
    assert total[4] == AGE_ADDITION


def test_default_components_match_the_starting_commit_through_2040():
    people = LEGACY_RECORDS + [
        pensioner(70, 221.20),
        pensioner(85, 169.75),
        pensioner(90, 169.75 + 0.001),
        pensioner(70, 56.34),
        pensioner(90, 0),
    ]
    sim = projected_simulation(people)
    for year in YEARS:
        types = calculate(sim, "state_pension_type", year)
        age = calculate(sim, "age", year)
        original_weekly = np.array([person["weekly"] for person in people])
        age_addition = AGE_ADDITION * receives_age_addition(types, age, original_weekly)
        expected = np.vstack([legacy_components(sim, year), age_addition])
        np.testing.assert_array_equal(
            parts(sim, year), expected.astype(np.float32), err_msg=str(year)
        )


def test_projection_uses_only_the_data_year_split_across_the_forecast_boundary():
    people = RETYPED + UNCHANGED
    types = ["BASIC", "BASIC", "NEW", "BASIC", "NEW"]
    inputs = split_for_records(people, types)
    sim = projected_simulation(people, person_inputs=inputs)
    assert max(sim.dataset.years) == 2032
    for name, values in inputs.items():
        np.testing.assert_allclose(calculate(sim, name, 2027), values, **FLOAT32)
        sim.set_input(name, 2030, np.full(len(people), -99))

    weekly = data_year_net_weekly(sim, people)
    np.testing.assert_allclose(
        parts(sim, DATA_YEAR).sum(axis=0),
        weekly * 52 + [0, 0, 0, AGE_ADDITION, 0],
        **FLOAT32,
    )
    for year in (2027, 2030, 2032, 2033):
        assert calculate(sim, "state_pension_type", year).tolist() == [
            "NEW",
            "NEW",
            "NONE",
            "BASIC",
            "NEW",
        ]
        expected = legacy_components(sim, year)
        np.testing.assert_allclose(parts(sim, year)[:3, :3], expected[:, :3], **FLOAT32)
        assert parts(sim, year)[2, 0] == 0
        assert parts(sim, year)[2, 1] > 0
        # The unchanged records follow the supplied split in every year.
        rates = flat_rates(sim, year)
        supplied = WEEKS_IN_YEAR * np.stack(
            [
                [inputs[FLAT_SHARE][3] * rates["BASIC"], 0],
                [0, inputs[FLAT_SHARE][4] * rates["NEW"]],
                inputs[ADDON_WEEKLY][3:] * cpi_ratio(sim, year),
            ]
        )
        np.testing.assert_allclose(parts(sim, year)[:3, 3:], supplied, **FLOAT32)
        assert (np.abs(supplied - expected[:, 3:]) > 1).any()

    before, after = parts(sim, 2032), parts(sim, 2033)
    rates_before, rates_after = flat_rates(sim, 2032), flat_rates(sim, 2033)
    growth = [
        rates_after["BASIC"] / rates_before["BASIC"],
        rates_after["NEW"] / rates_before["NEW"],
        cpi_ratio(sim, 2033, 2032),
        1,
    ]
    np.testing.assert_allclose(after, before * np.array(growth)[:, None], **FLOAT32)


def test_new_to_basic_and_none_to_new_use_the_period_type_cap():
    people = [pensioner(70, 240), pensioner(60, 230)]
    observed = year_dataset(
        people, DATA_YEAR, person_inputs=split_for_records(people, ["NEW", "NONE"])
    )
    dataset = UKMultiYearDataset(
        datasets=[observed, year_dataset(people, 2030, ages=[85, 70])]
    )
    sim = Microsimulation(dataset=dataset)
    assert calculate(sim, "state_pension_type", DATA_YEAR).tolist() == ["NEW", "NONE"]
    assert calculate(sim, "state_pension_type", 2030).tolist() == ["BASIC", "NEW"]
    for year in YEARS:
        retyped = calculate(sim, "state_pension_type", year) != ["NEW", "NONE"]
        retyped[1] = True
        np.testing.assert_allclose(
            parts(sim, year)[:3, retyped],
            legacy_components(sim, year)[:, retyped],
            **FLOAT32,
            err_msg=str(year),
        )


def test_situation_uses_the_calculation_year_and_annualises_both_parts_at_52_weeks():
    year = 2026
    people = [pensioner(90, 75.25), pensioner(70, 241.30)]
    for person, kind in zip(people, ("BASIC", "NEW")):
        base = situation(person["age"], kind, person["weekly"], year)
        baseline = Simulation(situation=base)
        inputs = split_for_records([person], [kind], year=year)
        base["people"]["person"].update(
            {name: {year: values[0]} for name, values in inputs.items()}
        )
        supplied = Simulation(situation=base)
        assert not supplied.built_from_dataset

        weekly = net_weekly(person, kind)
        expected_flat = 0.5 * weekly * WEEKS_IN_YEAR
        result = parts(supplied, year)[:, 0]
        assert result[0 if kind == "BASIC" else 1] == pytest.approx(
            expected_flat, **{"rel": FLOAT32["rtol"], "abs": FLOAT32["atol"]}
        )
        np.testing.assert_allclose(
            result[2], weekly * WEEKS_IN_YEAR - expected_flat, **FLOAT32
        )
        np.testing.assert_allclose(
            result.sum(), person["weekly"] * WEEKS_IN_YEAR, **FLOAT32
        )
        for variable in TOTALS:
            np.testing.assert_allclose(
                calculate(supplied, variable, year),
                calculate(baseline, variable, year),
                **FLOAT32,
            )


def test_float32_report_at_the_full_new_rate_accepts_a_zero_addon():
    """The float32 report sits a fraction of a penny above the full rate, so
    the cap split pays a few hundredths of a penny as additional pension. In
    the data year the supplied split keeps State Pension exactly where the
    cap split puts it, which takes one float32 step of add-on; later years
    pay the supplied zero."""
    person = pensioner(70, 221.20)
    cap_split = projected_simulation([person])
    sim = projected_simulation(
        [person], person_inputs={FLAT_SHARE: [1], ADDON_WEEKLY: [0]}
    )
    total = calculate(sim, "state_pension", DATA_YEAR)
    np.testing.assert_array_equal(
        total, calculate(cap_split, "state_pension", DATA_YEAR)
    )
    assert 0 <= parts(sim, DATA_YEAR)[2, 0] <= np.spacing(total[0])
    for year in (DATA_YEAR, 2027, 2033):
        if year > DATA_YEAR:
            assert parts(sim, year)[2, 0] == 0
        np.testing.assert_allclose(
            parts(sim, year)[1, 0],
            flat_rates(sim, year)["NEW"] * WEEKS_IN_YEAR,
            **FLOAT32,
        )


@pytest.mark.parametrize("weekly", [169.50, 100], ids=["at-cap", "below-cap"])
def test_zero_addon_refit_with_strict_underflow(weekly):
    share = np.float32(weekly) / np.float32(169.50)
    sim = stored_basic_situation(weekly, {FLAT_SHARE: share, ADDON_WEEKLY: 0})
    with np.errstate(under="raise"):
        assert calculate(sim, "additional_state_pension", DATA_YEAR)[0] == 0


def test_overlap_uses_the_whole_cap_split_in_later_years():
    people = [pensioner(85, 250), pensioner(85, 40)]
    sim = projected_simulation(
        people, person_inputs=split_for_records(people, ["BASIC"] * 2)
    )
    for year in (2027, 2033):
        basic, new, addon = legacy_components(sim, year)
        gross = calculate(sim, "state_pension", year)
        denominator = basic + new + addon + AGE_ADDITION
        for variable, age_overlaps in (
            ("overlapping_state_pension", False),
            ("carer_support_payment_overlapping_state_pension", True),
        ):
            fraction = (basic + age_overlaps * AGE_ADDITION) / denominator
            np.testing.assert_allclose(
                calculate(sim, variable, year), gross * fraction, **FLOAT32
            )
            assert abs(gross[0] * fraction[0] - basic[0]) > 1


@pytest.mark.parametrize(
    "share, addon, variable, reason",
    [
        (-0.01, 100, FLAT_SHARE, "between zero"),
        (1.01, 100, FLAT_SHARE, "capped at one"),
        (0.99, 0, FLAT_SHARE, "covered by the report"),
        (0.25, -0.01, ADDON_WEEKLY, "non-negative"),
        (0.25, 20, ADDON_WEEKLY, "add up to the report"),
    ],
)
def test_infeasible_inputs_name_the_first_offending_row(share, addon, variable, reason):
    people = [pensioner(85, 50.25), pensioner(85, 100.25)]
    with pytest.raises(
        ValueError, match=f"{variable} at row 1 in {DATA_YEAR} .*{reason}"
    ):
        sim = projected_simulation(
            people, person_inputs={FLAT_SHARE: [0, share], ADDON_WEEKLY: [50, addon]}
        )
        calculate(sim, "basic_state_pension", 2027)


def test_near_zero_float32_addon_remains_non_negative():
    person = pensioner(70, 221.20)
    sim = projected_simulation(
        [person], person_inputs={FLAT_SHARE: [1], ADDON_WEEKLY: [-1e-5]}
    )
    total = calculate(sim, "state_pension", DATA_YEAR)
    np.testing.assert_array_equal(
        total, calculate(projected_simulation([person]), "state_pension", DATA_YEAR)
    )
    assert 0 <= parts(sim, DATA_YEAR)[2, 0] <= np.spacing(total[0])
    assert parts(sim, 2027)[2, 0] == 0


def test_age_addition_reform_keeps_the_supplied_pieces_at_the_legislated_split():
    people = [pensioner(85, 125.25), pensioner(77, 125)]
    inputs = split_for_records(people, ["BASIC", "BASIC"])
    baseline = projected_simulation(people, person_inputs=inputs)
    reformed = Microsimulation(
        dataset=year_dataset(people, DATA_YEAR, person_inputs=inputs),
        reform={
            "gov.dwp.state_pension.age_addition.amount": 10,
            "gov.dwp.state_pension.age_addition.age": 75,
        },
    )
    for year in (DATA_YEAR, 2027, 2030):
        expected = parts(baseline, year)
        result = parts(reformed, year)
        np.testing.assert_allclose(result[:3], expected[:3], **FLOAT32)
        basic_type = calculate(reformed, "state_pension_type", year) == "BASIC"
        np.testing.assert_array_equal(result[3], basic_type * 10 * WEEKS_IN_YEAR)


# An 85-year-old on the basic State Pension in 2024-25 reporting £115.00 a
# week: half the £169.50 full rate (£84.75), £30.00 of additional pension
# (SERPS) and the 25p age addition.
LEGAL_PIECES = {"flat_share": 0.5, "addon_weekly": 30.0, "weekly": 115.0}


def legal_pieces_dataset(**person_inputs):
    person = pensioner(85, LEGAL_PIECES["weekly"])
    inputs = {
        FLAT_SHARE: [LEGAL_PIECES["flat_share"]],
        ADDON_WEEKLY: [LEGAL_PIECES["addon_weekly"]],
    }
    return year_dataset([person], DATA_YEAR, person_inputs={**inputs, **person_inputs})


def test_known_legal_pieces_round_trip_and_follow_their_own_indices():
    sim = Microsimulation(dataset=legal_pieces_dataset())
    basic, new, addon, age_addition = parts(sim, DATA_YEAR)
    np.testing.assert_array_equal(basic, [84.75 * WEEKS_IN_YEAR])
    np.testing.assert_array_equal(new, [0])
    np.testing.assert_array_equal(addon, [30 * WEEKS_IN_YEAR])
    np.testing.assert_array_equal(age_addition, [AGE_ADDITION])
    for year in (2027, 2030):
        basic, new, addon, age_addition = parts(sim, year)
        rate = flat_rates(sim, year)["BASIC"]
        np.testing.assert_allclose(basic, 0.5 * rate * WEEKS_IN_YEAR, **FLOAT32)
        np.testing.assert_allclose(
            addon, 30 * WEEKS_IN_YEAR * cpi_ratio(sim, year), **FLOAT32
        )
        np.testing.assert_array_equal(age_addition, [AGE_ADDITION])
        np.testing.assert_allclose(
            calculate(sim, "state_pension", year),
            basic + addon + age_addition,
            **FLOAT32,
        )


# Legal pieces (DESIGN.md §2): a basic State Pension of qualifying years
# over 30 beside additional pension, or a new State Pension of qualifying
# years over 35 (10 at least), with a protected payment only at the full
# rate. Amounts in pence a week.
LEGAL_PIECE = st.one_of(
    st.tuples(
        st.just("BASIC"),
        st.integers(1, 30).map(lambda years: years / 30),
        st.integers(0, 30_000),
    ),
    st.tuples(
        st.just("NEW"),
        st.integers(10, 34).map(lambda years: years / 35),
        st.just(0),
    ),
    st.tuples(st.just("NEW"), st.just(1.0), st.integers(0, 30_000)),
)
LEGAL_RECORDS = st.lists(
    st.tuples(LEGAL_PIECE, st.integers(66, 100), st.booleans()),
    min_size=1,
    max_size=20,
)


@PROPERTY_SETTINGS
@given(records=LEGAL_RECORDS, year=st.integers(2025, 2030))
def test_generated_legal_pieces_round_trip_under_their_own_indices(records, year):
    """Records built from legal pieces drawn on their own: a share of the
    type's full rate and a CPI-linked add-on, with the age addition where it
    is due. The share they imply is at most the cap split's, the data-year
    totals do not move, and each piece comes back under its own uprating."""
    types = [kind for (kind, _, _), _, _ in records]
    shares = np.array([share for (_, share, _), _, _ in records])
    addons = np.array([pence / 100 for (_, _, pence), _, _ in records])
    ages = [age for _, age, _ in records]
    legislated = system.parameters.gov.dwp.state_pension
    rates = {
        kind: getattr(legislated, f"{leaf}_state_pension").amount(DATA_YEAR)
        for kind, leaf in (("BASIC", "basic"), ("NEW", "new"))
    }
    flats = shares * by_type(np.array(types), rates["BASIC"], rates["NEW"])
    due = receives_age_addition(types, ages, np.ones(len(records)))
    weekly = flats + addons + AGE_ADDITION_WEEKLY * due
    people = [
        pensioner(age, float(amount), male)
        for (_, age, male), amount in zip(records, weekly)
    ]
    pinned = {"state_pension_type": types}
    split = {FLAT_SHARE: shares, ADDON_WEEKLY: addons}
    without = projected_simulation(people, person_inputs=pinned)
    supplied = projected_simulation(people, person_inputs={**pinned, **split})

    assert (shares <= calculate(without, FLAT_SHARE, DATA_YEAR) + 1e-6).all()
    for variable in TOTALS:
        np.testing.assert_array_equal(
            calculate(supplied, variable, DATA_YEAR),
            calculate(without, variable, DATA_YEAR),
            err_msg=variable,
        )
    is_basic = np.array(types) == "BASIC"
    for period in (DATA_YEAR, year):
        basic, new, addon, age_addition = parts(supplied, period)
        flat = shares * WEEKS_IN_YEAR
        period_rates = flat_rates(supplied, period)
        np.testing.assert_allclose(
            basic, np.where(is_basic, flat * period_rates["BASIC"], 0), **FLOAT32
        )
        np.testing.assert_allclose(
            new, np.where(is_basic, 0, flat * period_rates["NEW"]), **FLOAT32
        )
        # The pinned type carries forward, but the add-on waits for State
        # Pension age in the period, which rises past an age held at 66 (as
        # test_the_addon_waits_for_state_pension_age_in_the_period checks).
        over_spa = calculate(supplied, "is_SP_age", period)
        np.testing.assert_allclose(
            addon,
            np.where(over_spa, addons * WEEKS_IN_YEAR * cpi_ratio(supplied, period), 0),
            **FLOAT32,
            err_msg=str(period),
        )
        np.testing.assert_array_equal(age_addition, AGE_ADDITION * due)


def test_a_rate_reform_from_the_data_year_pays_the_share_of_the_reformed_rate():
    """#2122: the data-year flat part is the share of the reformed rate."""
    reform = {BSP: {f"{DATA_YEAR}-01-01.2100-12-31": 200}}
    sim = Microsimulation(dataset=legal_pieces_dataset(), reform=reform)
    assert flat_rates(sim, DATA_YEAR)["BASIC"] == 200
    basic, new, addon, age_addition = parts(sim, DATA_YEAR)
    np.testing.assert_allclose(basic, [0.5 * 52 * 200], **FLOAT32)
    np.testing.assert_allclose(addon, [52 * 30], **FLOAT32)
    np.testing.assert_allclose(
        calculate(sim, "state_pension", DATA_YEAR),
        [0.5 * 52 * 200 + 52 * 30 + AGE_ADDITION],
        **FLOAT32,
    )


def test_a_reform_after_the_data_year_leaves_every_data_year_total_alone():
    year = 2025
    people = [pensioner(85, 40), pensioner(85, 45)]
    shared = {"care_hours": 35, "would_claim_carers_allowance": True}
    reform = {BSP: {"2026-01-01.2100-12-31": 200}}

    def build(inputs, reform=None):
        dataset = year_dataset(people, year, person_inputs={**shared, **inputs})
        dataset.household = dataset.household.assign(region=["LONDON", "SCOTLAND"])
        return Microsimulation(dataset=dataset, reform=reform)

    inputs = split_for_records(people, ["BASIC"] * 2, year=year)
    without, supplied = build({}, reform), build(inputs, reform)
    current_law = build(inputs)
    assert calculate(without, "carers_allowance", year)[0] > 0
    assert calculate(without, "carer_support_payment", year)[1] > 0
    for variable in (
        "state_pension",
        "overlapping_state_pension",
        "carers_allowance",
        "carer_support_payment",
    ):
        np.testing.assert_array_equal(
            calculate(supplied, variable, year),
            calculate(without, variable, year),
            err_msg=variable,
        )
    np.testing.assert_array_equal(parts(supplied, year), parts(current_law, year))
    assert flat_rates(supplied, 2027)["BASIC"] == 200
    np.testing.assert_allclose(
        parts(supplied, 2027)[0],
        inputs[FLAT_SHARE] * 200 * WEEKS_IN_YEAR,
        **FLOAT32,
    )


class nobody_is_over_state_pension_age(Reform):
    def apply(self):
        class is_SP_age(Variable):
            value_type = bool
            entity = Person
            label = "Whether the person is State Pension Age"
            definition_period = YEAR

            def formula(person, period, parameters):
                return person("age", period) < 0

        self.update_variable(is_SP_age)


# A man of 85 on a BASIC pension and a woman of 70 on a NEW one, with a split
# that fits their current-law types in the data year.
RETYPED_BY_REFORM = [pensioner(85, 115), pensioner(70, 200, male=False)]
RETYPED_BY_REFORM_TYPES = ["BASIC", "NEW"]


@pytest.mark.parametrize(
    "reform, types",
    [
        # The man is under a State Pension age of 90 (1,080 months) in the
        # data year.
        ({MALE_PENSION_AGE: 1080}, ["NONE", "NEW"]),
        # With no new State Pension before 2101, the woman's type is BASIC.
        ({NSP_ACTIVE: {"2000-01-01.2100-12-31": False}}, ["BASIC", "BASIC"]),
        # Nobody is over State Pension age.
        (nobody_is_over_state_pension_age, ["NONE", "NONE"]),
    ],
    ids=["undated-pension-age", "no-new-state-pension", "redefined-is-SP-age"],
)
def test_a_reform_that_retypes_the_data_year_keeps_the_cap_split(reform, types):
    """Design review F2: a reform in force in the data year that changes a
    person's State Pension type or age there would check the split against a
    type it was not built for, and refuse it. The split gives way to the cap
    split instead, for everyone, as before the split inputs existed."""
    inputs = split_for_records(RETYPED_BY_REFORM, RETYPED_BY_REFORM_TYPES, 0.9)

    def build(person_inputs):
        dataset = year_dataset(
            RETYPED_BY_REFORM, DATA_YEAR, person_inputs=person_inputs
        )
        return Microsimulation(dataset=dataset, reform=reform)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        supplied, without = build(inputs), build({})
        assert calculate(supplied, "state_pension_type", DATA_YEAR).tolist() == types
        for year in (DATA_YEAR, DATA_YEAR + 1, DATA_YEAR + 6):
            np.testing.assert_array_equal(
                parts(supplied, year), parts(without, year), err_msg=str(year)
            )
            for variable in ("state_pension", "overlapping_state_pension"):
                np.testing.assert_array_equal(
                    calculate(supplied, variable, year),
                    calculate(without, variable, year),
                    err_msg=f"{variable} {year}",
                )
    ignored = split_ignored(caught)
    assert ignored, "no StatePensionSplitIgnoredWarning"
    assert f"supplied for {DATA_YEAR} is ignored" in str(ignored[0].message)
    # Once per simulation: a later year warns no more.
    with warnings.catch_warnings(record=True) as again:
        warnings.simplefilter("always")
        calculate(supplied, "state_pension", DATA_YEAR + 2)
    assert not split_ignored(again)


def split_ignored(caught):
    return [
        w for w in caught if issubclass(w.category, StatePensionSplitIgnoredWarning)
    ]


def test_reform_warning_explains_dates_and_remedies():
    with pytest.warns(StatePensionSplitIgnoredWarning) as caught:
        sim = Microsimulation(
            dataset=legal_pieces_dataset(), reform={MALE_PENSION_AGE: 1080}
        )
        calculate(sim, "state_pension", DATA_YEAR)
    warning = str(split_ignored(caught)[0].message)
    assert "from 2023 in a reform dict" in warning
    assert "from 2000 through Reform.from_dict or parameter_changes" in warning
    assert "2026-01-01.2100-12-31" in warning
    assert "or drop both inputs" in warning


def test_delaying_future_new_pension_start_keeps_the_split():
    year = 2015
    dataset = year_dataset(
        [pensioner(70, 100)], year, person_inputs={FLAT_SHARE: [0], ADDON_WEEKLY: [100]}
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sim = Microsimulation(
            dataset=dataset, reform={NSP_ACTIVE: {"2016-01-01.2016-12-31": False}}
        )
        rates = sim.tax_benefit_system.parameters.gov.dwp.state_pension
        assert not rates.new_state_pension.active(2016)
        assert rates.new_state_pension.active(2017)
        assert (
            calculate(sim, "additional_state_pension", year)[0] == 100 * WEEKS_IN_YEAR
        )
    assert not split_ignored(caught)


def test_the_type_rules_follow_current_law_without_a_reform():
    """Core loads each variable file as a module of its own, so the
    simulation's State Pension type Enum is a different class from the one
    an import of the file gives. Without a reform the check still finds the
    model's own type rules, so a supplied split stays in use."""
    sim = Microsimulation(dataset=legal_pieces_dataset())
    person = sim.populations["person"]
    for variable_class in _type_rule_classes():
        assert not redefines(person, variable_class, period_(DATA_YEAR))
    assert type_follows_current_law(person, DATA_YEAR)


def test_a_pension_age_reform_after_the_data_year_keeps_the_split():
    """A State Pension age reform from 2026 leaves the data-year type and age
    alone, so the data year keeps the supplied split."""
    reform = {MALE_PENSION_AGE: {"2026-01-01.2100-12-31": 1080}}
    inputs = split_for_records(RETYPED_BY_REFORM, RETYPED_BY_REFORM_TYPES, 0.9)

    def build(person_inputs, reform=None):
        dataset = year_dataset(
            RETYPED_BY_REFORM, DATA_YEAR, person_inputs=person_inputs
        )
        return Microsimulation(dataset=dataset, reform=reform)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        reformed, current_law = build(inputs, reform), build(inputs)
        cap_split = build({}, reform)
        assert calculate(reformed, "state_pension_type", DATA_YEAR).tolist() == [
            "BASIC",
            "NEW",
        ]
        assert calculate(reformed, "state_pension_type", 2026).tolist() == [
            "NONE",
            "NEW",
        ]
        np.testing.assert_array_equal(
            parts(reformed, DATA_YEAR), parts(current_law, DATA_YEAR)
        )
        assert not np.array_equal(
            parts(reformed, DATA_YEAR), parts(cap_split, DATA_YEAR)
        )
        parts(reformed, 2026)
    # Neither a reform after the data year nor current law ignores the split.
    assert not split_ignored(caught)


def test_a_supplied_split_never_pays_a_carer_supplement_the_cap_split_does_not():
    """A Scottish carer on the new State Pension reporting £86.45 a week, the
    Carer Support Payment rate, gets no payment and no supplement; a split
    whose float32 total fell short of the report by £0.0005 would pay the
    full supplement."""
    year = 2026
    people = [pensioner(70, 86.45)]
    shared = {"care_hours": 35, "would_claim_carers_allowance": True}

    def build(inputs):
        dataset = year_dataset(people, year, person_inputs={**shared, **inputs})
        dataset.household = dataset.household.assign(region=["SCOTLAND"])
        return Microsimulation(dataset=dataset)

    without = build({})
    supplied = build({FLAT_SHARE: [0.03], ADDON_WEEKLY: [79.211]})
    assert calculate(supplied, "state_pension_type", year).tolist() == ["NEW"]
    assert calculate(supplied, "additional_state_pension", year)[0] > 4000
    np.testing.assert_array_equal(
        calculate(supplied, "state_pension", year),
        calculate(without, "state_pension", year),
    )
    for variable in ("carer_support_payment", "scottish_carer_supplement"):
        assert calculate(without, variable, year)[0] == 0, variable
        assert calculate(supplied, variable, year)[0] == 0, variable


def test_a_split_below_state_pension_age_in_the_data_year_keeps_the_cap_split():
    """An explicit BASIC type below State Pension age pays the cap split's
    basic pension; the add-on would pay nothing, so the split is not used."""
    year = 2024
    base = situation(60, "BASIC", 100, year)
    cap_split = Simulation(situation=base)
    base["people"]["person"].update({FLAT_SHARE: {year: 0}, ADDON_WEEKLY: {year: 100}})
    supplied = Simulation(situation=base)
    assert not calculate(supplied, "is_SP_age", year)[0]
    np.testing.assert_array_equal(parts(supplied, year), parts(cap_split, year))
    assert parts(supplied, year)[0, 0] == pytest.approx(5200, abs=0.01)


def abolish(*names, year=2024):
    """A reform that abolishes each variable through gov.abolitions, which
    the baseline doesn't hold, from the start of ``year``."""
    from policyengine_core.parameters import Parameter, ParameterNode

    class Abolish(Reform):
        def apply(self):
            if "abolitions" not in self.parameters.gov.children:
                self.parameters.gov.add_child(
                    "abolitions", ParameterNode("gov.abolitions", data={})
                )
            for name in names:
                self.parameters.gov.abolitions.add_child(
                    name,
                    Parameter(
                        f"gov.abolitions.{name}",
                        data={"values": {f"{year}-01-01": True}},
                    ),
                )

    return Abolish


def test_an_abolished_component_keeps_the_cap_split():
    """Core pays nil for an abolished component whatever its formula gives,
    so the split is off for all three, as for a neutralised one: the full
    basic pension and no additional pension, overlapping in full, where the
    split would pay half the basic pension."""
    year = 2024
    base = situation(70, "BASIC", 200, year)
    rate = flat_rates(Simulation(situation=base), year)["BASIC"]
    assert rate < 200
    base["people"]["person"].update(
        {FLAT_SHARE: {year: 0.5}, ADDON_WEEKLY: {year: 200 - 0.5 * rate}}
    )
    sim = Simulation(situation=base, reform=abolish("additional_state_pension"))
    assert calculate(sim, "additional_state_pension", year)[0] == 0
    for variable in ("state_pension", "overlapping_state_pension"):
        assert calculate(sim, variable, year)[0] == pytest.approx(
            rate * WEEKS_IN_YEAR, abs=0.01
        ), variable


def stored_basic_with_split(year):
    """A BASIC pensioner reporting 200 a week, with a split supplied for the
    year and basic State Pension stored at the full rate, and that rate."""
    base = situation(70, "BASIC", 200, year)
    rate = flat_rates(Simulation(situation=base), year)["BASIC"]
    base["people"]["person"].update(
        {
            FLAT_SHARE: {year: 0.5},
            ADDON_WEEKLY: {year: 200 - 0.5 * rate},
            "basic_state_pension": {year: rate * WEEKS_IN_YEAR},
        }
    )
    return base, rate


def test_a_stored_component_warns_that_the_split_is_ignored():
    """A basic State Pension stored for the year turns a supplied split off
    for everyone, as a dataset column for it would; the model says so once."""
    year = 2024
    base, rate = stored_basic_with_split(year)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sim = Simulation(situation=base)
        additional = calculate(sim, "additional_state_pension", year)[0]
        calculate(sim, "state_pension", year)
        calculate(sim, "overlapping_state_pension", year)
    ignored = split_ignored(caught)
    assert len(ignored) == 1
    assert "is stored for 2024" in str(ignored[0].message)
    # The cap split: everything above the full rate is additional pension.
    assert additional == pytest.approx((200 - rate) * WEEKS_IN_YEAR, abs=0.01)


def test_an_error_filter_raises_each_time_the_split_is_ignored():
    """Under an ``error`` warnings filter, every calculation that ignores a
    supplied split raises: the model marks the warning as given only once it
    has been issued, so a repeat never returns the cap split in silence."""
    year = 2024
    base, _ = stored_basic_with_split(year)
    sim = Simulation(situation=base)
    with warnings.catch_warnings():
        warnings.simplefilter("error", StatePensionSplitIgnoredWarning)
        for _ in range(2):
            with pytest.raises(StatePensionSplitIgnoredWarning):
                sim.calculate("additional_state_pension", year)


def test_overlap_without_a_split_never_reads_the_report():
    """With neither split input, the overlap reads only the components, as it
    did before the inputs existed: a report that raises is never read."""

    class RaisingReport(Reform):
        def apply(self):
            class state_pension_reported_excluding_age_addition(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR

                def formula(person, period, parameters):
                    raise AssertionError("the report was read")

            self.update_variable(state_pension_reported_excluding_age_addition)

    year = 2024
    sim = Simulation(
        situation={
            "people": {
                "person": {
                    "age": {year: 70},
                    "state_pension_type": {year: "BASIC"},
                    "basic_state_pension": {year: 5_200},
                    "new_state_pension": {year: 0},
                    "additional_state_pension": {year: 0},
                    "state_pension_age_addition": {year: 0},
                }
            },
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {"household": {"members": ["person"]}},
        },
        reform=RaisingReport,
    )
    assert calculate(sim, "overlapping_state_pension", year)[0] == pytest.approx(
        5_200, abs=0.01
    )


def test_a_2014_basic_situation_needs_no_new_state_pension_rate():
    sim = Simulation(situation=situation(70, "BASIC", 120, 2014))
    rate = flat_rates(sim, 2014)["BASIC"]
    assert rate < 120
    assert calculate(sim, "basic_state_pension", 2014)[0] == pytest.approx(
        rate * WEEKS_IN_YEAR, abs=0.01
    )
    assert calculate(sim, "additional_state_pension", 2014)[0] == pytest.approx(
        (120 - rate) * WEEKS_IN_YEAR, abs=0.01
    )


def test_a_tiny_report_with_no_split_supplied_is_never_checked():
    sim = projected_simulation([pensioner(70, 1e-44)])
    for year in (DATA_YEAR, 2027):
        assert (parts(sim, year) >= 0).all()


def test_the_split_is_checked_against_current_law_under_a_scenario():
    """no_economic_assumptions freezes the 2027 rate below current law's. The
    split is checked against current law's rate, then pays its share of the
    frozen rate and its add-on; the cap split would pay the whole report as
    basic pension."""
    from policyengine_uk.scenarios import no_economic_assumptions
    from policyengine_uk.tax_benefit_system import processed_parameters

    year = 2027
    rate = processed_parameters().gov.dwp.state_pension.basic_state_pension.amount(year)
    net = 0.5 * rate + 30
    dataset = year_dataset(
        [pensioner(85, net + AGE_ADDITION_WEEKLY)],
        year,
        person_inputs={FLAT_SHARE: [0.5], ADDON_WEEKLY: [30]},
    )
    sim = Microsimulation(dataset=dataset, scenario=no_economic_assumptions)
    frozen = flat_rates(sim, year)["BASIC"]
    assert net < frozen < rate
    np.testing.assert_allclose(
        parts(sim, year)[:3, 0],
        [0.5 * frozen * WEEKS_IN_YEAR, 0, 30 * WEEKS_IN_YEAR],
        **FLOAT32,
    )


@pytest.mark.parametrize(
    "people, inputs, message",
    [
        (
            [pensioner(85, 50.25), pensioner(60, 100)],
            {FLAT_SHARE: [0, 0.1], ADDON_WEEKLY: [50, 100]},
            f"{FLAT_SHARE} at row 1 .*between zero",
        ),
        (
            [pensioner(85, 50.25), pensioner(85, 100.25)],
            {FLAT_SHARE: [0, 0], ADDON_WEEKLY: [50, np.inf]},
            f"{ADDON_WEEKLY} at row 1 .*finite",
        ),
        (
            [pensioner(85, 50.25), pensioner(85, 0.25)],
            {FLAT_SHARE: [0, 0], ADDON_WEEKLY: [50, float(FLOAT32_TINY)]},
            f"{ADDON_WEEKLY} at row 1 .*zero for a zero report",
        ),
        (
            [pensioner(85, 50.25), pensioner(85, 100.25)],
            {FLAT_SHARE: [0, 0.5]},
            f"{ADDON_WEEKLY} must be supplied for {DATA_YEAR} with {FLAT_SHARE}",
        ),
    ],
)
def test_invalid_or_partial_splits_are_refused(people, inputs, message):
    with pytest.raises(ValueError, match=message):
        sim = projected_simulation(people, person_inputs=inputs)
        calculate(sim, "state_pension", 2027)


@pytest.mark.parametrize("report", [np.inf, -np.inf])
def test_infinite_report_is_refused_with_a_supplied_split(report):
    sim = stored_basic_situation(report, {FLAT_SHARE: 0, ADDON_WEEKLY: 0})
    with pytest.raises(
        ValueError, match="state_pension_reported at row 0 in 2024 .*finite"
    ):
        calculate(sim, "state_pension", DATA_YEAR)


def test_a_nan_share_is_refused():
    """policyengine-core refuses NaN in datasets and in set_input, so check
    the refusal on the split check itself."""
    from policyengine_uk.utils.state_pension import _check_split_inputs

    with pytest.raises(ValueError, match=f"{FLAT_SHARE} at row 1 in 2024 .*finite"):
        _check_split_inputs(
            2024,
            np.array([50, 100], dtype=np.float32) * WEEKS_IN_YEAR,
            np.array([169.5, 169.5]),
            np.array([0, np.nan]),
            np.array([50, 100]),
        )


def test_a_nonfinite_share_gets_its_own_error_whatever_numpys_error_settings():
    """A NONE row has a zero cap, so an infinite share times the cap is an
    invalid operation; the named error still comes first."""
    from policyengine_uk.utils.state_pension import _check_split_inputs

    with np.errstate(all="raise"):
        with pytest.raises(ValueError, match=f"{FLAT_SHARE} at row 0 in 2024 .*finite"):
            _check_split_inputs(
                2024,
                np.array([100], dtype=np.float32) * WEEKS_IN_YEAR,
                np.array([0.0]),
                np.array([np.inf]),
                np.array([0.0]),
            )


def test_a_nonfinite_share_on_a_subnormal_report_gets_its_own_error():
    """Review r3's case: dividing an annual report of eight of float32's
    smallest subnormals by 52 underflows, and the named error still comes
    first under NumPy's strictest underflow setting."""
    sit = situation(70, "BASIC", 0, DATA_YEAR)
    person = sit["people"]["person"]
    person["state_pension_reported"] = {DATA_YEAR: float(8 * FLOAT32_TINY)}
    person[FLAT_SHARE] = {DATA_YEAR: np.inf}
    person[ADDON_WEEKLY] = {DATA_YEAR: 0}
    with np.errstate(under="raise"):
        with pytest.raises(
            ValueError, match=f"{FLAT_SHARE} at row 0 in {DATA_YEAR} .*finite"
        ):
            calculate(Simulation(situation=sit), "state_pension", DATA_YEAR)


def test_data_year_totals_stay_exact_for_clamped_zero_and_subnormal_reports():
    """A feasible split leaves every data-year total as it was, bit for bit,
    including a flat part whose float32 amount exceeds the total (the refit
    lowers it to the total), zero reports and a subnormal one."""
    people = [
        pensioner(85, 100.25),  # £100.00 a week less the age addition
        pensioner(70, 0),
        pensioner(85, 0.25),  # the age addition alone
        pensioner(70, float(FLOAT32_TINY) * 8 / WEEKS_IN_YEAR),
        pensioner(70, 230),
    ]
    inputs = {
        FLAT_SHARE: [0.5899706, 0, 0, 0, 1],
        ADDON_WEEKLY: [0, 0, 0, 0, 230 - 221.20],
    }
    without = projected_simulation(people)
    supplied = projected_simulation(people, person_inputs=inputs)
    assert calculate(supplied, "state_pension_type", DATA_YEAR).tolist() == [
        "BASIC",
        "NEW",
        "BASIC",
        "NEW",
        "NEW",
    ]
    reported = calculate(
        without, "state_pension_reported_excluding_age_addition", DATA_YEAR
    )
    assert reported[1] == reported[2] == 0
    assert 0 < reported[3] < np.finfo(np.float32).tiny
    # Unfitted, the supplied flat part would exceed the cap split's total.
    unfitted = np.float32(float(np.float32(0.5899706)) * 169.50 * WEEKS_IN_YEAR)
    assert unfitted > parts(without, DATA_YEAR)[:3, 0].sum()
    for variable in TOTALS:
        np.testing.assert_array_equal(
            calculate(supplied, variable, DATA_YEAR),
            calculate(without, variable, DATA_YEAR),
            err_msg=variable,
        )
    assert parts(supplied, DATA_YEAR)[0, 0] <= parts(without, DATA_YEAR)[:3, 0].sum()


def test_each_component_alone_equals_the_full_calculation_in_the_data_year():
    """In the data year a supplied split fits all three components together.
    Asked for alone, each gives the value the full calculation gives,
    including where the refit lowers the flat part, and State Pension stays
    the cap split's."""
    people = [pensioner(85, 100.25), pensioner(70, 86.45), pensioner(85, 250)]
    inputs = {
        FLAT_SHARE: [0.5899706, 0.03, 0.5],
        ADDON_WEEKLY: [0, 86.45 - 0.03 * 221.20, 249.75 - 0.5 * 169.50],
    }
    full = projected_simulation(people, person_inputs=inputs)
    expected = parts(full, DATA_YEAR)
    assert expected[2, 0] == 0
    assert (expected[2, 1:] > 0).all()
    for index, variable in enumerate(COMPONENTS):
        alone = projected_simulation(people, person_inputs=inputs)
        np.testing.assert_array_equal(
            calculate(alone, variable, DATA_YEAR), expected[index], err_msg=variable
        )
    without = projected_simulation(people)
    np.testing.assert_array_equal(
        calculate(full, "state_pension", DATA_YEAR),
        calculate(without, "state_pension", DATA_YEAR),
    )


@pytest.mark.parametrize(
    "weekly, basic, split, gross, overlap",
    [
        # Review r2's case: the split would pay the £100 again as add-on.
        (100, 5200, {FLAT_SHARE: 0, ADDON_WEEKLY: 100}, 5200, 5200),
        (
            200,
            3000,
            {FLAT_SHARE: 0.5, ADDON_WEEKLY: 200 - 0.5 * 169.50},
            3000 + 30.5 * WEEKS_IN_YEAR,
            3000,
        ),
    ],
)
def test_a_stored_component_keeps_the_cap_split_for_all_three(
    weekly, basic, split, gross, overlap
):
    """Core reads a stored component in place of its formula, so a supplied
    split could not keep the components' total. All three keep the cap split,
    and the overlap uses the components as stored, as before the split
    inputs existed: an old State Pension overlaps without its additional
    pension."""
    year = DATA_YEAR

    def build(inputs):
        sit = situation(70, "BASIC", weekly, year)
        person = sit["people"]["person"]
        person["basic_state_pension"] = {year: basic}
        person.update({name: {year: value} for name, value in inputs.items()})
        return Simulation(situation=sit)

    direct, both = build({}), build(split)
    for variable in COMPONENTS + list(TOTALS):
        np.testing.assert_array_equal(
            calculate(both, variable, year),
            calculate(direct, variable, year),
            err_msg=variable,
        )
    assert calculate(both, "state_pension", year)[0] == pytest.approx(gross, abs=0.01)
    assert calculate(both, "overlapping_state_pension", year)[0] == pytest.approx(
        overlap, abs=0.01
    )


def stored_basic_situation(weekly, inputs, basic=None, year=DATA_YEAR):
    sit = situation(70, "BASIC", weekly, year)
    person = sit["people"]["person"]
    person.update({name: {year: value} for name, value in inputs.items()})
    if basic is not None:
        person["basic_state_pension"] = {year: basic}
    return Simulation(situation=sit)


def assert_same_components_and_totals(sim, expected, year=DATA_YEAR, label=""):
    for variable in COMPONENTS + list(TOTALS):
        np.testing.assert_array_equal(
            calculate(sim, variable, year),
            calculate(expected, variable, year),
            err_msg=f"{label} {variable}",
        )


def test_a_component_core_reads_from_its_cache_keeps_the_cap_split():
    """Core reads a value ``put_in_cache`` stored without ``derived=True`` in
    place of the component's formula, as it reads an input. Review r3's
    case: £5,200 of basic State Pension cached for a £100 BASIC report would,
    with E1 = 0 and E2 = £100, pay the £100 again as add-on. All three
    components keep the cap split, and a share supplied without its add-on
    is never checked."""

    def cached(inputs):
        sim = stored_basic_situation(100, inputs)
        sim.get_holder("basic_state_pension").put_in_cache(
            np.array([5200], dtype=np.float32), period_(DATA_YEAR)
        )
        return sim

    expected = cached({})
    assert calculate(expected, "state_pension", DATA_YEAR).tolist() == [5200]
    for inputs in ({FLAT_SHARE: 0, ADDON_WEEKLY: 100}, {FLAT_SHARE: 0}):
        assert_same_components_and_totals(cached(inputs), expected, label=inputs)


@pytest.mark.parametrize("copy", ["branch", "clone"])
@pytest.mark.parametrize("calculated", COMPONENTS + ["state_pension"])
def test_a_component_stored_after_a_calculation_gives_the_cap_split(calculated, copy):
    """A basic State Pension set on a branch or a clone after the split gave
    a value leaves every component and total as in a simulation built with
    it: the split's £5,200 add-on is not paid beside a stored £5,200."""
    split = {FLAT_SHARE: 0, ADDON_WEEKLY: 100}
    sim = stored_basic_situation(100, split)
    calculate(sim, calculated, DATA_YEAR)
    stored = sim.get_branch("stored") if copy == "branch" else sim.clone()
    stored.set_input("basic_state_pension", DATA_YEAR, [5200])
    expected = stored_basic_situation(100, split, basic=5200)
    assert calculate(expected, "state_pension", DATA_YEAR).tolist() == [5200]
    assert_same_components_and_totals(stored, expected)


class neutralize_additional_state_pension(Reform):
    def apply(self):
        self.neutralize_variable("additional_state_pension")


@pytest.mark.parametrize("split", [{}, {FLAT_SHARE: 0.5, ADDON_WEEKLY: 115.25}])
def test_a_reform_that_removes_a_component_keeps_the_overlap_of_what_is_paid(
    split,
):
    """Review r3's case: with additional State Pension neutralised, a £200
    BASIC report pays the full basic rate, £8,814, and all of it overlaps,
    as before the split inputs existed. The overlap does not rebuild the
    £1,586 add-on the reform removed, and a supplied split, whose add-on Core
    would not pay, gives way to the cap split."""
    sim = stored_basic_situation(200, split)
    sim.apply_reform(neutralize_additional_state_pension)
    assert calculate(sim, "additional_state_pension", DATA_YEAR).tolist() == [0]
    for variable in (
        "basic_state_pension",
        "state_pension",
        "overlapping_state_pension",
    ):
        assert calculate(sim, variable, DATA_YEAR)[0] == pytest.approx(
            169.50 * WEEKS_IN_YEAR, abs=0.01
        ), variable


class double_september_cpi_on_1_july(Reform):
    def apply(self):
        def modify(parameters):
            index = parameters.get_child(CPI_INDEX)
            january = index(f"{DATA_YEAR}-01-01")
            index.update(period=f"day:{DATA_YEAR}-07-01", value=2 * january)
            return parameters

        self.modify_parameters(modify)


def test_a_year_from_another_day_of_the_data_year_is_uprated_from_it():
    """A year from 1 July 2024 is not the data year, so its add-on rises by
    September CPI from the data year, as before the split inputs existed.
    With the index doubled on 1 July alone, a £200 BASIC report's £30.50 a
    week add-on pays £3,172 for that year."""
    shifted = f"year:{DATA_YEAR}-07"
    sit = situation(70, "BASIC", 200, DATA_YEAR)
    person = sit["people"]["person"]
    person["state_pension_type"][shifted] = "BASIC"
    person["is_SP_age"] = {shifted: True}
    sim = Simulation(situation=sit, reform=double_september_cpi_on_1_july)
    index = sim.tax_benefit_system.parameters.get_child(CPI_INDEX)
    assert index(f"{DATA_YEAR}-07-01") == 2 * index(f"{DATA_YEAR}-01-01")
    assert sim.calculate("additional_state_pension", shifted)[0] == pytest.approx(
        2 * 30.5 * WEEKS_IN_YEAR, abs=0.01
    )


def test_split_inputs_for_any_other_year_are_ignored():
    """Only a pair supplied for the data year itself is the data-year split:
    a part or a pair for the year before or after changes nothing and is
    never checked."""
    people = [pensioner(85, 100.25)]
    without = projected_simulation(people)
    for inputs in (
        {FLAT_SHARE: {2023: 0}},
        {FLAT_SHARE: {2023: 0}, ADDON_WEEKLY: {2023: 100}},
        {ADDON_WEEKLY: {2025: 100}},
        {FLAT_SHARE: {2025: 0}, ADDON_WEEKLY: {2025: 100}},
        {FLAT_SHARE: {2023: 5}, ADDON_WEEKLY: {2025: -1}},
    ):
        sim = projected_simulation(people)
        for name, values in inputs.items():
            for year, value in values.items():
                sim.set_input(name, year, [value])
        for year in (DATA_YEAR, 2025, 2027):
            np.testing.assert_array_equal(
                parts(sim, year), parts(without, year), err_msg=f"{inputs} {year}"
            )


def test_a_standalone_component_reads_only_what_it_needs():
    """basic_state_pension alone reads neither September CPI nor the new
    State Pension rate, as before the split inputs existed: a 2009 basic
    pension, and a 2014 basic pension beside an explicit new one."""
    alone = situation(70, "BASIC", 120, 2009)
    alone["people"]["person"]["is_SP_age"] = {2009: True}
    sim = Simulation(situation=alone)
    assert calculate(sim, "basic_state_pension", 2009).tolist() == [95.25 * 52]
    pair = situation(70, "BASIC", 100, 2014)
    pair["people"]["other"] = situation(70, "NEW", 100, 2014)["people"]["person"]
    pair["benunits"]["other"] = {"members": ["other"]}
    pair["households"]["household"]["members"].append("other")
    sim = Simulation(situation=pair)
    assert calculate(sim, "basic_state_pension", 2014).tolist() == [5200.0, 0.0]


def test_the_cap_split_keeps_a_float32_quotient():
    """A float32 weekly report divided by a scalar full rate keeps a float32
    quotient, as before the split inputs existed: £90.05 a week of basic State
    Pension in 2024-25 pays £4,682.6005859375 a year, not the
    £4,682.60009765625 a float64 quotient gives."""
    sim = Simulation(situation=situation(70, "BASIC", 90.05, DATA_YEAR))
    assert calculate(sim, "basic_state_pension", DATA_YEAR)[0] == np.float32(
        4682.6005859375
    )
    assert np.float32(4682.6005859375) != np.float32(4682.60009765625)


def test_the_addon_waits_for_state_pension_age_in_the_period():
    """An explicit basic State Pension at 75 in the data year and 60 in 2026
    keeps the supplied half share in 2026, so it pays half the 2026 full
    rate, not the cap split's full rate; the add-on is paid only from State
    Pension age in the period."""
    person = pensioner(75, 200)
    pinned = {"state_pension_type": ["BASIC"]}
    split = {FLAT_SHARE: [0.5], ADDON_WEEKLY: [200 - 0.5 * 169.50]}
    observed = year_dataset([person], DATA_YEAR, person_inputs={**pinned, **split})
    later = year_dataset([person], 2026, ages=[60], person_inputs=pinned)
    sim = Microsimulation(dataset=UKMultiYearDataset(datasets=[observed, later]))
    assert calculate(sim, "is_SP_age", DATA_YEAR).tolist() == [True]
    assert calculate(sim, "is_SP_age", 2026).tolist() == [False]
    assert calculate(sim, "state_pension_type", 2026).tolist() == ["BASIC"]
    assert parts(sim, DATA_YEAR)[2, 0] == pytest.approx(115.25 * 52, abs=0.01)
    basic, new, addon, _ = parts(sim, 2026)
    np.testing.assert_allclose(
        basic, [0.5 * flat_rates(sim, 2026)["BASIC"] * WEEKS_IN_YEAR], **FLOAT32
    )
    assert new.tolist() == addon.tolist() == [0]


def test_an_undated_new_rate_reform_pays_the_share_of_its_rate_in_the_data_year():
    """#2122 with an undated reform, which also sets the data year's rate: on
    a half share, a £300 new State Pension pays £150 a week, and the £10
    add-on is paid as supplied."""
    dataset = year_dataset(
        [pensioner(70, 0.5 * 221.20 + 10)],
        DATA_YEAR,
        person_inputs={FLAT_SHARE: [0.5], ADDON_WEEKLY: [10.0]},
    )
    sim = Microsimulation(dataset=dataset, reform={NSP: 300})
    assert flat_rates(sim, DATA_YEAR)["NEW"] == 300
    assert calculate(sim, "state_pension_type", DATA_YEAR).tolist() == ["NEW"]
    assert calculate(sim, "new_state_pension", DATA_YEAR).tolist() == [7800]
    assert calculate(sim, "additional_state_pension", DATA_YEAR).tolist() == [520]
    assert calculate(sim, "state_pension", DATA_YEAR).tolist() == [8320]


def test_supplying_the_split_the_model_would_assign_changes_no_total():
    """Generated records (seeded): the split inputs' own defaults, supplied
    back as the data-year split, leave every data-year total exactly as it
    was, and every later component within float32 rounding of the cap
    split."""
    rng = np.random.default_rng(2122)
    edges = [0, 0.25, 1e-40, 169.5, 169.75, 221.19, 221.2, 221.21, 400]
    weekly = np.concatenate([rng.uniform(0, 450, 80 - len(edges)), edges])
    people = [
        pensioner(int(age), float(amount), bool(male))
        for age, amount, male in zip(
            rng.integers(55, 101, len(weekly)), weekly, rng.random(len(weekly)) < 0.5
        )
    ]
    without = projected_simulation(people)
    defaults = {
        name: calculate(without, name, DATA_YEAR) for name in (FLAT_SHARE, ADDON_WEEKLY)
    }
    supplied = projected_simulation(people, person_inputs=defaults)
    types = calculate(without, "state_pension_type", DATA_YEAR)
    assert {"BASIC", "NEW", "NONE"} <= set(types)
    for variable in ("state_pension", "overlapping_state_pension"):
        np.testing.assert_array_equal(
            calculate(supplied, variable, DATA_YEAR),
            calculate(without, variable, DATA_YEAR),
            err_msg=variable,
        )
    # The cap split's own pair, supplied back, gives its components exactly.
    np.testing.assert_array_equal(parts(supplied, DATA_YEAR), parts(without, DATA_YEAR))
    for year in (2026, 2030, 2035):
        np.testing.assert_allclose(
            parts(supplied, year), parts(without, year), **FLOAT32, err_msg=str(year)
        )


@PROPERTY_SETTINGS
@given(
    people=PEOPLE,
    fraction=st.floats(0, 1),
    basic_rate=st.floats(1, 500),
    new_rate=st.floats(1, 500),
    rate_change_year=st.sampled_from([None, DATA_YEAR, 2026]),
    prices=st.tuples(st.floats(0.5, 3), st.floats(0.5, 3)),
    year=st.integers(2027, 2030),
    data=st.data(),
)
def test_feasible_pieces_follow_their_own_rates_and_reconstruct_the_report(
    people, fraction, basic_rate, new_rate, rate_change_year, prices, year, data
):
    ages = data.draw(
        st.lists(st.integers(55, 100), min_size=len(people), max_size=len(people)),
        label="Period ages",
    )
    people = people + UNCHANGED
    ages += [person["age"] for person in UNCHANGED]
    observed = year_dataset(people, DATA_YEAR)
    later = year_dataset(people, year, ages=ages)
    dataset = UKMultiYearDataset(datasets=[observed, later])
    current = Microsimulation(dataset=dataset)
    original_type = calculate(current, "state_pension_type", DATA_YEAR)
    weekly = data_year_net_weekly(current, people)
    inputs = split_inputs(weekly, original_type, fraction)
    observed.person = observed.person.assign(**inputs)
    for name, values in inputs.items():
        current.set_input(name, DATA_YEAR, values)

    def rate_change(rate):
        if rate_change_year is None:
            return rate
        return {f"{rate_change_year}-01-01.2100-12-31": rate}

    reform = {BSP: rate_change(basic_rate), NSP: rate_change(new_rate)}
    reformed = Microsimulation(dataset=dataset, reform=reform)
    scenario = Scenario(
        parameter_changes={CPI_INDEX: {str(year - 1): prices[0], str(year): prices[1]}}
    )
    price_case = Microsimulation(dataset=dataset, scenario=scenario)
    assert parts(current, DATA_YEAR)[2, -1] > 0
    index = price_case.tax_benefit_system.parameters.get_child(CPI_INDEX)
    assert (index(year - 1), index(year)) == pytest.approx(prices)

    data_rates = flat_rates(current, DATA_YEAR)
    original_weekly = stored_weekly(people)
    for period in YEARS:
        types = calculate(current, "state_pension_type", period)
        paid = types != "NONE"
        same_type = paid & (types == original_type)
        age = calculate(current, "age", period)
        expected_age_addition = AGE_ADDITION * receives_age_addition(
            types, age, original_weekly
        )
        unaltered = parts(current, period)
        changed_rates = parts(reformed, period)
        changed_prices = parts(price_case, period)
        np.testing.assert_allclose(changed_rates[2:], unaltered[2:], **FLOAT32)
        np.testing.assert_allclose(
            changed_prices[[0, 1, 3]], unaltered[[0, 1, 3]], **FLOAT32
        )
        np.testing.assert_allclose(
            changed_prices[2],
            unaltered[2] * cpi_ratio(price_case, period) / cpi_ratio(current, period),
            **FLOAT32,
        )
        for sim, components in (
            (current, unaltered),
            (reformed, changed_rates),
            (price_case, changed_prices),
        ):
            assert (components >= 0).all()
            basic, new, addon, age_addition = components
            rates = flat_rates(sim, period)
            assert (
                basic <= rates["BASIC"] * WEEKS_IN_YEAR * (1 + FLOAT32["rtol"])
            ).all()
            assert (new <= rates["NEW"] * WEEKS_IN_YEAR * (1 + FLOAT32["rtol"])).all()

            expected = legacy_components(sim, period)
            cpi = cpi_ratio(sim, period)
            expected[:, same_type] = (
                WEEKS_IN_YEAR
                * np.stack(
                    [
                        (types == "BASIC") * inputs[FLAT_SHARE] * rates["BASIC"],
                        (types == "NEW") * inputs[FLAT_SHARE] * rates["NEW"],
                        inputs[ADDON_WEEKLY] * cpi,
                    ]
                )[:, same_type]
            )
            np.testing.assert_allclose(components[:3], expected, **FLOAT32)
            np.testing.assert_array_equal(components[:3, ~paid], 0)
            np.testing.assert_array_equal(age_addition, expected_age_addition)
            flat_ratio = by_type(
                types,
                rates["BASIC"] / data_rates["BASIC"],
                rates["NEW"] / data_rates["NEW"],
            )
            restored = (basic[paid] + new[paid]) / flat_ratio[paid] + addon[paid] / cpi
            np.testing.assert_allclose(
                restored, weekly[paid] * WEEKS_IN_YEAR, **FLOAT32
            )
            np.testing.assert_allclose(
                components.sum(axis=0),
                expected.sum(axis=0) + expected_age_addition,
                **FLOAT32,
            )
    full_record = (original_type != "NONE") & (original_weekly >= AGE_ADDITION_WEEKLY)
    np.testing.assert_allclose(
        parts(current, DATA_YEAR).sum(axis=0)[full_record],
        original_weekly[full_record] * WEEKS_IN_YEAR,
        **FLOAT32,
    )


@PROPERTY_SETTINGS
@given(
    weekly=st.floats(0, 600),
    low=st.floats(0, 0.5),
    high=st.floats(0.5, 1),
    kind=st.sampled_from(["BASIC", "NEW"]),
    invalid_extra=st.floats(0.01, 100),
)
def test_increasing_the_share_transfers_the_same_amount_out_of_the_addon(
    weekly, low, high, kind, invalid_extra
):
    age = 85 if kind == "BASIC" else 70
    included = AGE_ADDITION_WEEKLY if kind == "BASIC" else 0
    people = [pensioner(age, weekly + included)] * 2
    reported = stored_weekly(people)
    inputs = split_inputs(reported - included, [kind] * 2, np.array([low, high]))
    sim = projected_simulation(people, person_inputs=inputs)
    basic, new, addon, age_addition = parts(sim, DATA_YEAR)
    flat = basic + new
    assert flat[1] >= flat[0]
    assert addon[1] <= addon[0]
    np.testing.assert_allclose(flat[1] - flat[0], addon[0] - addon[1], **FLOAT32)
    np.testing.assert_allclose(
        flat + addon + age_addition, reported * WEEKS_IN_YEAR, **FLOAT32
    )

    zero_report = (
        calculate(sim, "state_pension_reported_excluding_age_addition", DATA_YEAR)[1]
        == 0
    )
    reason = "zero for a zero report" if zero_report else "add up"
    sim.set_input(ADDON_WEEKLY, DATA_YEAR, inputs[ADDON_WEEKLY] + [0, invalid_extra])
    with pytest.raises(
        ValueError, match=f"{ADDON_WEEKLY} at row 1 in {DATA_YEAR} .*{reason}"
    ):
        calculate(sim, "additional_state_pension", DATA_YEAR)


class FemalePensionAgeTimetable(Reform):
    def apply(self):
        class is_male(Variable):
            value_type = bool
            entity = Person
            definition_period = YEAR

            def formula(person, period, parameters):
                return person.filled_array(False)

        self.update_variable(is_male)


class MarginalPensionAgeScale(Reform):
    def apply(self):
        def modify(parameters):
            scale = parameters.gov.dwp.state_pension.age.age_by_birth_date
            scale.metadata["type"] = "marginal_amount"
            return parameters

        self.modify_parameters(modify)


class EarlierPensionableBirthday(Reform):
    def apply(self):
        class date_of_birth(Variable):
            value_type = int
            entity = Person
            definition_period = YEAR

            def formula(person, period, parameters):
                # Age 73 on 6 October 2024, qualifying just before 6 April 2016.
                if period.start.year == DATA_YEAR:
                    return person.filled_array(19510405)
                return person.filled_array(0)

        self.update_variable(date_of_birth)


def pension_reform_before_data_load(reform):
    # A plain structural Reform class is otherwise applied after the July UC
    # setup, which can already have calculated State Pension.
    scenario = Scenario.from_reform(reform)
    scenario.applied_before_data_load = True
    return scenario


def calculate_pension_during_setup(monkeypatch, year, check, before=None):
    """Check the rules before the first pension calculation in the test simulation."""
    from policyengine_uk.scenarios import universal_credit_july_2025_reform

    original = universal_credit_july_2025_reform.simulation_modifier
    called = []

    def modifier(sim):
        if not called:
            called.append(sim)
            for name in ("state_pension", *COMPONENTS):
                assert (
                    sim.get_holder(name).get_array(period_(year), sim.branch_name)
                    is None
                )
            if before is not None:
                before(sim)
            check(sim)
            calculate(sim, "state_pension", year)
        original(sim)

    monkeypatch.setattr(
        universal_credit_july_2025_reform, "simulation_modifier", modifier
    )
    return called


def assert_reform_warning(caught, cause, year=DATA_YEAR):
    ignored = split_ignored(caught)
    assert len(ignored) == 1
    text = str(ignored[0].message)
    assert f"supplied for {year} is ignored" in text
    assert cause in text
    assert "everyone gets the split at the legislated full rate" in text


@pytest.mark.parametrize(
    "name,replacement,stores_birthday,keeps_split",
    [
        pytest.param("person_weight", 2, True, True, id="person_weight-stored"),
        pytest.param("person_weight", 2, False, False, id="person_weight-drawn"),
        pytest.param("household_weight", 2, True, True, id="household_weight-stored"),
        pytest.param("household_weight", 2, False, False, id="household_weight-drawn"),
        pytest.param("person_id", 100, True, True, id="person_id-stored"),
        pytest.param("person_id", 100, False, False, id="person_id-drawn"),
        pytest.param("gender", "FEMALE", True, False, id="gender-stored"),
        pytest.param(
            "months_since_last_birthday",
            9,
            True,
            False,
            id="months_since_last_birthday-stored",
        ),
    ],
)
def test_birthday_storage_and_type_redefinitions(
    monkeypatch, name, replacement, stores_birthday, keeps_split
):
    class RedefineTypeDependency(Reform):
        def apply(self):
            def formula(population, period, parameters):
                return population.filled_array(replacement)

            self.update_variable(type(name, (Variable,), {"formula": formula}))

    birthday = "months_since_last_birthday"
    dataset = year_dataset(
        [pensioner(70, 200)],
        DATA_YEAR,
        person_inputs={FLAT_SHARE: [0], ADDON_WEEKLY: [200]},
    )
    if not stores_birthday:
        dataset.person = dataset.person.drop(columns=birthday)

    if keeps_split:
        current = parts(Microsimulation(dataset=dataset), DATA_YEAR)

    def check(sim):
        assert sim.built_from_dataset
        assert (sim.get_array(birthday, DATA_YEAR) is not None) == stores_birthday

    first = calculate_pension_during_setup(monkeypatch, DATA_YEAR, check)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sim = Microsimulation(
            dataset=dataset,
            scenario=pension_reform_before_data_load(RedefineTypeDependency),
        )
        assert first == [sim]
        reformed = parts(sim, DATA_YEAR)

    if keeps_split:
        assert not split_ignored(caught)
        np.testing.assert_array_equal(reformed, current)
        np.testing.assert_array_equal(reformed[:, 0], [0, 0, 10400, 0])
    else:
        assert_reform_warning(caught, f"redefines {name}")
        np.testing.assert_array_equal(reformed[:, 0], [0, 10400, 0, 0])

    if not stores_birthday:
        with pytest.warns(StatePensionSplitIgnoredWarning, match=birthday):
            sim.subsample(n=1, seed=0)
        assert {FLAT_SHARE, ADDON_WEEKLY}.isdisjoint(sim.dataset[DATA_YEAR].person)
        np.testing.assert_array_equal(parts(sim, DATA_YEAR), reformed)
        np.testing.assert_array_equal(
            parts(Microsimulation(dataset=sim.dataset), DATA_YEAR), reformed
        )


def test_sex_reform_disables_the_split_for_everyone(monkeypatch):
    people = [{**pensioner(72, 200), "months": 0}, pensioner(68, 200, male=False)]
    pair = {FLAT_SHARE: [180 / 221.20] * 2, ADDON_WEEKLY: [20] * 2}
    current = projected_simulation(people, person_inputs=pair)
    assert birth_day(current.persons, period_(DATA_YEAR))[0] == 19521006
    assert calculate(current, "state_pension_type", DATA_YEAR).tolist() == [
        "NEW",
        "NEW",
    ]

    def check(sim):
        assert calculate(sim, "is_male", DATA_YEAR).tolist() == [False, False]
        assert calculate(sim, "state_pension_type", DATA_YEAR).tolist() == [
            "BASIC",
            "NEW",
        ]

    first = calculate_pension_during_setup(monkeypatch, DATA_YEAR, check)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sim = Microsimulation(
            dataset=year_dataset(people, DATA_YEAR, person_inputs=pair),
            scenario=pension_reform_before_data_load(FemalePensionAgeTimetable),
        )
        assert first == [sim]
        assert calculate(sim, "basic_state_pension", DATA_YEAR).tolist() == [8814, 0]
        assert calculate(sim, "additional_state_pension", DATA_YEAR).tolist() == [
            1586,
            0,
        ]
        assert calculate(sim, "new_state_pension", DATA_YEAR).tolist() == [0, 10400]
        parts(sim, DATA_YEAR + 1)
    assert_reform_warning(caught, "redefines is_male")


def test_sex_reform_disables_a_feasible_all_cpi_split_in_2015(monkeypatch):
    year = 2015
    people = [pensioner(63, 200)]
    pair = {FLAT_SHARE: [0], ADDON_WEEKLY: [200]}
    current = Microsimulation(dataset=year_dataset(people, year))
    assert calculate(current, "state_pension_type", year).tolist() == ["NONE"]

    def check(sim):
        assert calculate(sim, "is_male", year).tolist() == [False]
        assert calculate(sim, "state_pension_type", year).tolist() == ["BASIC"]

    first = calculate_pension_during_setup(monkeypatch, year, check)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sim = Microsimulation(
            dataset=year_dataset(people, year, person_inputs=pair),
            scenario=pension_reform_before_data_load(FemalePensionAgeTimetable),
        )
        assert first == [sim]
        assert calculate(sim, "basic_state_pension", year)[0] == pytest.approx(6029.40)
        assert calculate(sim, "additional_state_pension", year)[0] == pytest.approx(
            4370.60
        )
    assert_reform_warning(caught, "redefines is_male", year)


def test_date_of_birth_reform_disables_the_split(monkeypatch):
    people = [{**pensioner(73, 200), "months": 0}]
    pair = {FLAT_SHARE: [180 / 221.20], ADDON_WEEKLY: [20]}
    current = projected_simulation(people, person_inputs=pair)
    assert calculate(current, "state_pension_type", DATA_YEAR).tolist() == ["NEW"]

    def check(sim):
        assert calculate(sim, "date_of_birth", DATA_YEAR).tolist() == [19510405]
        assert calculate(sim, "state_pension_type", DATA_YEAR).tolist() == ["BASIC"]

    first = calculate_pension_during_setup(monkeypatch, DATA_YEAR, check)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sim = Microsimulation(
            dataset=year_dataset(people, DATA_YEAR, person_inputs=pair),
            scenario=pension_reform_before_data_load(EarlierPensionableBirthday),
        )
        assert first == [sim]
        assert calculate(sim, "basic_state_pension", DATA_YEAR).tolist() == [8814]
        assert calculate(sim, "additional_state_pension", DATA_YEAR).tolist() == [1586]
    assert_reform_warning(caught, "redefines date_of_birth")


def test_age_scale_evaluation_change_disables_the_split(monkeypatch):
    # The female timetable now adds both applicable age brackets.
    people = [pensioner(68, 200, male=False)]
    pair = {FLAT_SHARE: [180 / 221.20], ADDON_WEEKLY: [20]}
    current = projected_simulation(people, person_inputs=pair)
    assert calculate(current, "state_pension_type", DATA_YEAR).tolist() == ["NEW"]

    def check(sim):
        assert calculate(sim, "state_pension_age", DATA_YEAR).tolist() == [126]
        assert calculate(sim, "state_pension_type", DATA_YEAR).tolist() == ["NONE"]

    first = calculate_pension_during_setup(monkeypatch, DATA_YEAR, check)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sim = Microsimulation(
            dataset=year_dataset(people, DATA_YEAR, person_inputs=pair),
            scenario=pension_reform_before_data_load(MarginalPensionAgeScale),
        )
        assert first == [sim]
        assert calculate(sim, "state_pension", DATA_YEAR).tolist() == [0]
    assert_reform_warning(caught, "changes the State Pension age timetable")


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize("when", ["no-edit", "before", "after"])
@pytest.mark.parametrize("baseline", [False, True], ids=["main", "scenario-baseline"])
def test_subsample_keeps_post_load_age_inputs_distinct(when, baseline):
    people = [pensioner(70, 140), pensioner(70, 200)]
    inputs = split_for_records(people, ["NEW", "NEW"])
    dataset = year_dataset(
        people, DATA_YEAR, person_inputs={**inputs, "is_SP_age": True}
    )
    source = Microsimulation(dataset=dataset, scenario=Scenario() if baseline else None)
    sim = source.baseline if baseline else source
    if when == "before":
        sim.set_input("is_SP_age", DATA_YEAR, [True, True])
    with warnings.catch_warnings():
        warnings.simplefilter("error", StatePensionSplitIgnoredWarning)
        source.subsample(n=1, seed=3)
        sim = source.baseline if baseline else source
        if when != "before":
            np.testing.assert_array_equal(
                parts(sim, DATA_YEAR)[:, 0], [0, 5200, 5200, 0]
            )
    assert calculate(sim, "person_id", DATA_YEAR).tolist() == [1]
    if when == "no-edit":
        return
    if when == "after":
        # The dataset's own age input keeps the split. Even an equal
        # overwrite of that input after sampling must turn it off.
        sim.set_input("is_SP_age", DATA_YEAR, [True])
    with pytest.warns(StatePensionSplitIgnoredWarning, match="input for is_SP_age"):
        np.testing.assert_array_equal(parts(sim, DATA_YEAR)[:, 0], [0, 10400, 0, 0])


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize("supplied", [True, False])
def test_subsample_redraws_missing_birthdays_and_drops_any_split(supplied):
    # A one-person draw moves the first man from January to 6 April 1951,
    # the first NEW cohort. His original BASIC split would no longer fit.
    people = [pensioner(73, 160), pensioner(73, 180)]
    inputs = split_for_records(people, ["BASIC", "NEW"]) if supplied else {}
    dataset = year_dataset(people, DATA_YEAR, person_inputs=inputs)
    birthday = "months_since_last_birthday"
    dataset.person = dataset.person.drop(columns=birthday)
    sim = Microsimulation(dataset=dataset)
    assert calculate(sim, birthday, DATA_YEAR).tolist() == [9, 3]
    assert calculate(sim, "state_pension_type", DATA_YEAR).tolist() == ["BASIC", "NEW"]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sim.subsample(n=1, seed=0)
    assert bool(split_ignored(caught)) == supplied
    assert {birthday, FLAT_SHARE, ADDON_WEEKLY}.isdisjoint(
        sim.dataset[DATA_YEAR].person
    )
    for sample in (sim, sim.baseline, Microsimulation(dataset=sim.dataset)):
        assert calculate(sample, "person_id", DATA_YEAR).tolist() == [0]
        assert calculate(sample, birthday, DATA_YEAR).tolist() == [6]
        assert calculate(sample, "state_pension_type", DATA_YEAR).tolist() == ["NEW"]
        np.testing.assert_array_equal(parts(sample, DATA_YEAR)[:, 0], [0, 8320, 0, 0])


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize("stored", [True, False])
def test_subsample_dataset_requires_a_stored_birthday(stored):
    people = [{**pensioner(73, 160), "months": 9}, pensioner(73, 180)]
    inputs = split_for_records(people, ["BASIC", "NEW"])
    dataset = year_dataset(people, DATA_YEAR, person_inputs=inputs)
    if not stored:
        dataset.person = dataset.person.drop(columns="months_since_last_birthday")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sample = subsample_dataset(dataset, np.array([0, 1]), np.array([1, 0]))
    assert bool(split_ignored(caught)) == (not stored)
    assert inputs.keys() <= set(dataset.person)
    assert inputs.keys() & set(sample.person) == (set(inputs) if stored else set())
    expected = [4160, 0, 4160, 0] if stored else [0, 8320, 0, 0]
    np.testing.assert_allclose(
        parts(Microsimulation(dataset=sample), DATA_YEAR)[:, 0], expected
    )


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_post_load_gender_change_uses_cap_split():
    # Born 6 July 1952, BASIC under the female timetable and NEW under the male one.
    sim = projected_simulation(
        [pensioner(72, 169.50, male=False)],
        person_inputs={FLAT_SHARE: [1], ADDON_WEEKLY: [0]},
    )
    assert calculate(sim, "state_pension_type", DATA_YEAR).tolist() == ["BASIC"]
    sim.set_input("gender", DATA_YEAR, ["MALE"])
    assert calculate(sim, "state_pension_type", DATA_YEAR).tolist() == ["NEW"]
    with pytest.warns(StatePensionSplitIgnoredWarning, match="input for gender"):
        np.testing.assert_array_equal(parts(sim, DATA_YEAR)[:, 0], [0, 8814, 0, 0])


@pytest.mark.parametrize("eligible", [False, True], ids=["retypes", "equal-overwrite"])
def test_post_load_eligibility_input_disables_the_split(monkeypatch, eligible):
    # The dataset supplied True. Even setting the same value again is a
    # distinguishable scenario input, and turns the split off for everyone.
    def override(sim):
        assert sim.get_array("is_SP_age", DATA_YEAR).tolist() == [True]
        sim.set_input("is_SP_age", DATA_YEAR, np.array([eligible]))

    scenario = Scenario(simulation_modifier=override)

    def check(sim):
        assert calculate(sim, "is_SP_age", DATA_YEAR).tolist() == [eligible]
        assert calculate(sim, "state_pension_type", DATA_YEAR).tolist() == [
            "BASIC" if eligible else "NONE"
        ]

    first = calculate_pension_during_setup(
        monkeypatch, DATA_YEAR, check, before=scenario.simulation_modifier
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sim = Microsimulation(dataset=legal_pieces_dataset(is_SP_age=[True]))
        assert first == [sim]
        assert calculate(sim, "basic_state_pension", DATA_YEAR).tolist() == [
            5967 if eligible else 0
        ]
        assert calculate(sim, "state_pension", DATA_YEAR).tolist() == [
            5980 if eligible else 0
        ]
    assert_reform_warning(
        caught, "an input for is_SP_age was set after the dataset loaded"
    )


def test_misfitting_dataset_eligibility_column_names_possible_retyping(monkeypatch):
    def check(sim):
        assert calculate(sim, "is_SP_age", DATA_YEAR).tolist() == [False]
        assert calculate(sim, "state_pension_type", DATA_YEAR).tolist() == ["NONE"]

    calculate_pension_during_setup(monkeypatch, DATA_YEAR, check)
    with pytest.raises(ValueError, match=rf"{FLAT_SHARE} at row 0 in 2024") as error:
        Microsimulation(dataset=legal_pieces_dataset(is_SP_age=[False]))
    message = str(error.value)
    for phrase in (
        "A reform or scenario input in force in 2024 may have changed",
        "State Pension type, State Pension age or age",
        "a reform of is_male",
        "an input for is_SP_age",
        "drop both split inputs",
        "a date range that starts after 2024",
        "'2026-01-01.2100-12-31'",
    ):
        assert phrase in message


def test_a_typed_row_keeps_its_all_cpi_split_with_a_dataset_type_pin(monkeypatch):
    def check(sim):
        assert calculate(sim, "is_male", DATA_YEAR).tolist() == [False]
        assert calculate(sim, "state_pension_type", DATA_YEAR).tolist() == ["NEW"]

    first = calculate_pension_during_setup(monkeypatch, DATA_YEAR, check)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sim = Microsimulation(
            dataset=year_dataset(
                [pensioner(72, 200, male=False)],
                DATA_YEAR,
                person_inputs={
                    FLAT_SHARE: [0],
                    ADDON_WEEKLY: [200],
                    "state_pension_type": ["NEW"],
                },
            )
        )
        assert first == [sim]
        assert calculate(sim, "new_state_pension", DATA_YEAR).tolist() == [0]
        assert calculate(sim, "additional_state_pension", DATA_YEAR).tolist() == [10400]
    assert not split_ignored(caught)


def test_sex_reform_disables_the_split_even_when_nobody_is_retyped(monkeypatch):
    people = [pensioner(68, 200, male=False)]
    pair = {FLAT_SHARE: [0], ADDON_WEEKLY: [200]}
    current = projected_simulation(people, person_inputs=pair)
    assert calculate(current, "state_pension_type", DATA_YEAR).tolist() == ["NEW"]
    assert calculate(current, "new_state_pension", DATA_YEAR).tolist() == [0]

    def check(sim):
        assert calculate(sim, "is_male", DATA_YEAR).tolist() == [False]
        assert calculate(sim, "state_pension_type", DATA_YEAR).tolist() == ["NEW"]

    first = calculate_pension_during_setup(monkeypatch, DATA_YEAR, check)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sim = Microsimulation(
            dataset=year_dataset(people, DATA_YEAR, person_inputs=pair),
            scenario=pension_reform_before_data_load(FemalePensionAgeTimetable),
        )
        assert first == [sim]
        assert calculate(sim, "new_state_pension", DATA_YEAR).tolist() == [10400]
        assert calculate(sim, "additional_state_pension", DATA_YEAR).tolist() == [0]
    assert_reform_warning(caught, "redefines is_male")


class BranchEligibilityProbe(Reform):
    def apply(self):
        class branch_eligibility_probe(Variable):
            label = "Basic pension after a branch eligibility input"
            value_type = float
            entity = Person
            definition_period = YEAR

            def formula(person, period, parameters):
                person("basic_state_pension", period)
                branch = person.simulation.get_branch("pension_eligibility")
                branch.set_input("is_SP_age", period, [True])
                basic = branch.calculate("basic_state_pension", period)
                addon = branch.calculate("additional_state_pension", period)
                assert basic.tolist() == [5967]
                assert addon.tolist() == [0]
                return basic

        self.add_variable(branch_eligibility_probe)


def test_branch_type_input_during_parent_calculation_refreshes_the_split():
    sim = Microsimulation(dataset=legal_pieces_dataset(is_SP_age=[True]))
    sim.apply_reform(BranchEligibilityProbe)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        assert calculate(sim, "branch_eligibility_probe", DATA_YEAR).tolist() == [5967]
        np.testing.assert_array_equal(parts(sim, DATA_YEAR)[:, 0], [4407, 0, 1560, 13])
    assert_reform_warning(
        caught, "an input for is_SP_age was set after the dataset loaded"
    )


@pytest.mark.parametrize("edit", ["future-bracket", "bracket-order"])
def test_equivalent_data_year_age_timetable_keeps_the_split(edit):
    class EquivalentPensionAgeScale(Reform):
        def apply(self):
            def modify(parameters):
                scale = parameters.gov.dwp.state_pension.age.age_by_birth_date
                if edit == "future-bracket":
                    scale.brackets.append(
                        ParameterScaleBracket(
                            f"{scale.name}[{len(scale.brackets)}]",
                            data={
                                "threshold": {"2026-01-01": {"value": 19540601}},
                                "amount": {"2026-01-01": {"value": 900}},
                            },
                        )
                    )
                else:
                    scale.brackets.reverse()
                return parameters

            self.modify_parameters(modify)

    dataset = year_dataset(
        [pensioner(70, 200)],
        DATA_YEAR,
        person_inputs={FLAT_SHARE: [0], ADDON_WEEKLY: [200]},
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sim = Microsimulation(
            dataset=dataset,
            scenario=pension_reform_before_data_load(EquivalentPensionAgeScale),
        )
        amounts = parts(sim, DATA_YEAR)
    assert not split_ignored(caught), (
        amounts[:, 0],
        [str(w.message) for w in split_ignored(caught)],
    )
    np.testing.assert_array_equal(amounts[:, 0], [0, 0, 10400, 0])


def test_post_load_holder_eligibility_input_disables_the_split():
    sim = Microsimulation(dataset=legal_pieces_dataset(is_SP_age=[True]))
    np.testing.assert_array_equal(parts(sim, DATA_YEAR)[:, 0], [4407, 0, 1560, 13])
    sim.get_holder("is_SP_age").set_input(period_(DATA_YEAR), [True], sim.branch_name)
    sim.reset_calculations()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = parts(sim, DATA_YEAR)
    np.testing.assert_array_equal(result[:, 0], [5967, 0, 0, 13])
    assert_reform_warning(
        caught, "an input for is_SP_age was set after the dataset loaded"
    )


def test_parent_and_branch_each_warn_when_the_split_is_ignored():
    sim = Microsimulation(dataset=legal_pieces_dataset())
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sim.apply_reform(FemalePensionAgeTimetable)
        np.testing.assert_array_equal(parts(sim, DATA_YEAR)[:, 0], [5967, 0, 0, 13])
        parts(sim, DATA_YEAR + 1)
    assert_reform_warning(caught, "redefines is_male")

    branch = sim.get_branch("pension_warning")
    branch.drop_computed_arrays()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        np.testing.assert_array_equal(parts(branch, DATA_YEAR)[:, 0], [5967, 0, 0, 13])
        parts(branch, DATA_YEAR + 1)
        parts(sim, DATA_YEAR)
    assert_reform_warning(caught, "redefines is_male")


def test_constructor_applies_post_load_eligibility_scenario(monkeypatch):
    from policyengine_uk.scenarios import universal_credit_july_2025_reform

    setup = universal_credit_july_2025_reform.simulation_modifier
    events = []

    def record_setup(sim):
        events.append(("UC setup", sim))
        setup(sim)

    def override(sim):
        events.append(("post-load modifier", sim))
        sim.set_input("is_SP_age", DATA_YEAR, [True])

    monkeypatch.setattr(
        universal_credit_july_2025_reform, "simulation_modifier", record_setup
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sim = Microsimulation(
            dataset=legal_pieces_dataset(is_SP_age=[True]),
            scenario=Scenario(simulation_modifier=override),
        )
        np.testing.assert_array_equal(parts(sim, DATA_YEAR)[:, 0], [5967, 0, 0, 13])
    assert events == [
        ("UC setup", sim),
        ("UC setup", sim.baseline),
        ("post-load modifier", sim),
    ]
    assert_reform_warning(
        caught, "an input for is_SP_age was set after the dataset loaded"
    )


def test_branch_age_input_still_disables_the_split_after_reform_replay():
    class NoChange(Reform):
        def apply(self):
            pass

    sim = projected_simulation(
        [pensioner(70, 200)], person_inputs={FLAT_SHARE: [0], ADDON_WEEKLY: [200]}
    )
    branch = sim.get_branch("pension_age_input", clone_system=True)
    branch.set_input("age", DATA_YEAR, [70])
    branch.apply_reform(NoChange)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        np.testing.assert_array_equal(parts(branch, DATA_YEAR)[:, 0], [0, 10400, 0, 0])
        np.testing.assert_array_equal(parts(sim, DATA_YEAR)[:, 0], [0, 0, 10400, 0])
    assert_reform_warning(caught, "an input for age was set after the dataset loaded")


def test_constructor_can_refuse_the_pair_before_the_post_load_modifier(monkeypatch):
    from policyengine_uk.scenarios import universal_credit_july_2025_reform

    setup = universal_credit_july_2025_reform.simulation_modifier
    events = []

    def record_setup(sim):
        events.append("UC setup")
        setup(sim)

    def override(sim):
        events.append("post-load modifier")
        sim.set_input("is_SP_age", DATA_YEAR, [True])

    monkeypatch.setattr(
        universal_credit_july_2025_reform, "simulation_modifier", record_setup
    )
    with pytest.raises(ValueError, match=f"{FLAT_SHARE} at row 0 in {DATA_YEAR}"):
        Microsimulation(
            dataset=legal_pieces_dataset(is_SP_age=[False]),
            scenario=Scenario(simulation_modifier=override),
        )
    assert events == ["UC setup"]


def test_consecutive_resets_keep_a_raw_component_override():
    sim = stored_basic_situation(100, {FLAT_SHARE: 0, ADDON_WEEKLY: 100})
    assert calculate(sim, "additional_state_pension", DATA_YEAR).tolist() == [5200]
    sim.get_holder("basic_state_pension").put_in_cache(
        np.array([5200], dtype=np.float32), period_(DATA_YEAR)
    )
    sim.reset_calculations()
    sim.reset_calculations()
    with pytest.warns(StatePensionSplitIgnoredWarning):
        np.testing.assert_array_equal(parts(sim, DATA_YEAR)[:, 0], [5200, 0, 0, 0])


class BranchPairProbe(Reform):
    def apply(self):
        class branch_pair_probe(Variable):
            label = "Basic pension after replacing the pair on a branch"
            value_type = float
            entity = Person
            definition_period = YEAR

            def formula(person, period, parameters):
                person("basic_state_pension", period)
                person("additional_state_pension", period)
                # Core can rerun this formula after the branch write. Only
                # the first call should see and replace the original pair.
                first = "pension_pair" not in person.simulation.branches
                branch = person.simulation.get_branch("pension_pair")
                if first:
                    assert branch.calculate(FLAT_SHARE, period).tolist() == [0.5]
                    assert branch.calculate(ADDON_WEEKLY, period).tolist() == [30]
                    assert branch.calculate("basic_state_pension", period).tolist() == [
                        4407
                    ]
                    assert branch.calculate(
                        "additional_state_pension", period
                    ).tolist() == [1560]
                    branch.set_input(FLAT_SHARE, period, [0])
                    branch.set_input(ADDON_WEEKLY, period, [114.75])
                basic = branch.calculate("basic_state_pension", period)
                addon = branch.calculate("additional_state_pension", period)
                assert basic.tolist() == [0]
                assert addon.tolist() == [5967]
                return basic

        self.add_variable(branch_pair_probe)


def test_branch_pair_replacement_during_parent_calculation_refreshes_components():
    sim = Microsimulation(dataset=legal_pieces_dataset())
    sim.apply_reform(BranchPairProbe)
    assert calculate(sim, "branch_pair_probe", DATA_YEAR).tolist() == [0]
    np.testing.assert_array_equal(parts(sim, DATA_YEAR)[:, 0], [4407, 0, 1560, 13])
