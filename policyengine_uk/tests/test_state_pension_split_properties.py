"""Compare each person's supplied split with a fresh cap split after every edit."""

import numpy as np
import pandas as pd
import pytest
from hypothesis import example, given, settings, strategies as st
from policyengine_core.periods import period
from policyengine_core.reforms import Reform

from policyengine_uk import Microsimulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.model_api import Variable
from policyengine_uk.system import system
from policyengine_uk.tests.test_state_pension_components import (
    BSP,
    COMPONENTS,
    DATA_YEAR,
    NSP,
    calculate,
    flat_rates,
    year_dataset,
)
from policyengine_uk.tests.test_state_pension_legal_split import abolish
from policyengine_uk.utils.household_subset import household_subset

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

SHARE = "state_pension_flat_share"
ADDON = "state_pension_addon_weekly_base"
FITTED = "state_pension_split_type"
SPLIT = (SHARE, ADDON, FITTED)
TYPE = "state_pension_type"
BIRTHDAY = "months_since_last_birthday"
REPORT = "state_pension_reported"
AGE_RULE = "gov.dwp.state_pension.age.male.age"


def initial_simulation():
    # The first two people straddle the change of pension system. Their
    # all-additional splits still add up even when their type changes.
    people = [
        dict(age=73, male=True, months=9, weekly=160),
        dict(age=73, male=True, months=3, weekly=160),
        dict(age=79, male=True, months=3, weekly=114.75),
        dict(age=70, male=False, months=3, weekly=140.60),
    ]
    inputs = {
        SHARE: [0, 0, 0.5, 0.5],
        ADDON: [160, 160, 30, 30],
        FITTED: ["BASIC", "NEW", "BASIC", "NEW"],
    }
    data = year_dataset(people, DATA_YEAR, person_inputs=inputs)
    return Microsimulation(dataset=UKMultiYearDataset(datasets=[data]))


def recorded(sim, name, year=None):
    year = year or min(sim.dataset.years)
    # Read Core's original input, never a carried value or a formula result.
    return sim._get_recorded_input_array(name, period(year))


def fresh_control(sim):
    # Keep the reform definitions. Rebuild the entire population, including
    # every holder, from the surviving inputs only. No cached type survives.
    frame = sim.to_input_dataframe()
    frame = frame.drop(columns=[c for c in frame if c.split("__")[0] in SPLIT])
    control = sim.clone(clone_tax_benefit_system=False)
    control.build_from_dataframe(frame)
    # A 2027 extract can also hold a 2026 UC input. Keep it in its holder
    # without moving the report's observation year on frame reload (#3078).
    if min(control.dataset.years) < min(sim.dataset.years):
        control.dataset = UKMultiYearDataset(
            datasets=[
                control.dataset[y]
                for y in control.dataset.years
                if y >= min(sim.dataset.years)
            ]
        )
    return control


def check_components(sim, control=None):
    d = min(sim.dataset.years)
    if control is None:
        control = fresh_control(sim)
    assert min(control.dataset.years) == d
    share, addon, fitted = (recorded(sim, name) for name in SPLIT)
    kind = calculate(control, TYPE, d)
    np.testing.assert_array_equal(calculate(sim, TYPE, d), kind)
    eligible = calculate(control, "is_SP_age", d) & (kind != "NONE")
    if fitted is None or share is None:
        eligible[:] = False
        share = addon = np.zeros(len(kind))
    else:
        share, addon = share.astype(float), addon.astype(float)
        law = system.parameters.gov.dwp.state_pension
        annual = calculate(control, REPORT, d).astype(float)
        over_80 = (kind == "BASIC") & (calculate(control, "age", d) >= 80)
        weekly = np.maximum(annual - over_80 * 13, 0) / 52
        rate = np.where(
            kind == "BASIC",
            law.basic_state_pension.amount(d),
            law.new_state_pension.amount(d),
        )
        precision = np.finfo(np.float32)
        tolerance = 2 * np.maximum(precision.eps * weekly, precision.smallest_subnormal)
        eligible &= kind == fitted.decode_to_str()
        eligible &= np.abs(share * rate + addon - weekly) <= tolerance

    parameters = sim.tax_benefit_system.parameters
    index = parameters.gov.economic_assumptions.indices.september_cpi_uprating
    for year in (d, d + 1):
        use = eligible & (kind == calculate(control, TYPE, year))
        abolished = getattr(parameters(year).gov, "abolitions", None)
        if any(
            recorded(sim, name, year) is not None or getattr(abolished, name, False)
            for name in COMPONENTS
        ):
            use[:] = False
        rates = flat_rates(sim, year)
        expected = (
            (kind == "BASIC") * share * rates["BASIC"] * 52,
            (kind == "NEW") * share * rates["NEW"] * 52,
            calculate(control, "is_SP_age", year) * addon * 52 * index(year) / index(d),
        )
        for name, split in zip(COMPONENTS, expected):
            result = calculate(sim, name, year)
            cap = calculate(control, name, year)
            np.testing.assert_array_equal(result[~use], cap[~use], err_msg=name)
            # The data-year add-on is refitted to preserve the float32 total.
            np.testing.assert_allclose(
                result[use], split[use], rtol=0, atol=0.002, err_msg=name
            )


def new_pensions_from(year):
    class NewPensions(Reform):
        def apply(self):
            types = self.variables[TYPE].possible_values

            def formula(person, period, parameters):
                return np.where(person("is_SP_age", period), types.NEW, types.NONE)

            self.update_variable(type(TYPE, (Variable,), {f"formula_{year}": formula}))

    return NewPensions


VALUES = {
    TYPE: ("NEW", "BASIC", "NONE"),
    "age": (65, 72, 73, 79, 80),
    "gender": ("FEMALE", "MALE"),
    BIRTHDAY: (0, 3, 6, 9),
    "household_weight": (1, 2, 10),
    "person_weight": (1, 2, 10),
    REPORT: (0, 5200, 5967, 8320, 8333),
    SHARE: (0, 0.25, 0.5, 1),
    ADDON: (0, 30, 100, 160),
    FITTED: ("NEW", "BASIC"),
    "basic_state_pension": (0, 5200),
}


def edit(sim, action, name, row):
    d = min(sim.dataset.years)
    if action == "delete":
        sim.delete_arrays(name, d)
    else:
        when = {"write": d, "later": d + 1, "multi": f"year:{d}:2"}[action]
        if name == FITTED and recorded(sim, FITTED) is None:
            # Supply an explicit valid type on every row, even after deletion.
            values = ["BASIC"] * sim.persons.count
        else:
            values = calculate(sim, name, d).tolist()
        options = VALUES[name]
        values[row % len(values)] = options[row % len(options)]
        sim.set_input(name, when, values)
    if name in (SHARE, ADDON):
        missing = [part for part in (SHARE, ADDON) if recorded(sim, part) is None]
        if len(missing) == 1:
            # Check the invalid intermediate state, then finish removing the pair.
            abolitions = getattr(
                sim.tax_benefit_system.parameters(d).gov, "abolitions", None
            )
            if all(recorded(sim, part) is None for part in COMPONENTS) and not getattr(
                abolitions, "additional_state_pension", False
            ):
                with pytest.raises(ValueError, match=missing[0]):
                    calculate(sim, "new_state_pension", d)
            else:
                # A supplied or abolished component sets the split aside, so
                # nobody has it and its missing part raises no error. A computed
                # dictionary of a partly calculated pension supplies all three.
                assert not calculate(sim, "state_pension_uses_split", d).any()
            for part in (SHARE, ADDON):
                sim.delete_arrays(part, d)


def reload_simulation(sim, route):
    d = min(sim.dataset.years)
    if route in ("single", "later"):
        year = d + (route == "later")
        data = UKSingleYearDataset.from_simulation(sim, fiscal_year=year)
        complete = all(recorded(sim, name, year) is not None for name in SPLIT)
        assert set(data.person).intersection(SPLIT) == (
            set(SPLIT) if complete else set()
        )
        return Microsimulation(dataset=UKMultiYearDataset(datasets=[data]))
    if route == "dictionary":
        # Include calculated type and demographics, leaving the pension
        # components to be calculated afresh by the recipient.
        sim.drop_computed_arrays()
        calculate(sim, TYPE, d)
        columns = sim.to_input_dict(include_computed_variables=True)
        frame = pd.DataFrame(
            {
                f"{name}__{when}": values
                for name, periods in columns.items()
                for when, values in periods.items()
            }
        )
    else:
        frame = sim.to_input_dataframe()
    return Microsimulation(dataset=frame)


REFORMS = ("timetable", "retype", "abolish", "rates")
STEPS = st.one_of(
    st.tuples(
        st.sampled_from(["write", "delete", "later", "multi"]),
        st.sampled_from(tuple(VALUES)),
        st.integers(0, 19),
    ),
    st.tuples(st.just("reform"), st.sampled_from(REFORMS), st.integers(0, 1)),
    st.tuples(
        st.just("reload"),
        st.sampled_from(["single", "later", "frame", "dictionary"]),
        st.just(0),
    ),
    st.tuples(st.sampled_from(["sample", "subset"]), st.just(""), st.integers(0, 19)),
)


@pytest.mark.filterwarnings(
    "ignore::policyengine_uk.utils.state_pension.StatePensionSplitIgnoredWarning"
)
@settings(max_examples=24, deadline=None, derandomize=True)
@given(steps=st.lists(STEPS, min_size=3, max_size=7))
@example(
    steps=[
        ("reform", "timetable", 0),
        ("sample", "", 19),
        ("reload", "later", 0),
        ("reload", "later", 0),
        ("reload", "later", 0),
        ("sample", "", 12),
    ]
)
@example(
    steps=[
        ("delete", BIRTHDAY, 0),
        ("multi", "person_weight", 1),
        ("subset", "", 0),
        ("sample", "", 2),
        ("reload", "frame", 0),
    ]
)
@example(
    steps=[
        ("reform", "timetable", 0),
        ("reform", "rates", 1),
        ("reload", "dictionary", 0),
        ("delete", TYPE, 0),
        ("reform", "retype", 1),
    ]
)
@example(
    steps=[
        ("reform", "rates", 0),
        ("reform", "retype", 0),
        ("reform", "timetable", 1),
        ("reload", "single", 0),
        ("reform", "abolish", 0),
    ]
)
@example(
    steps=[
        ("delete", FITTED, 0),
        ("later", FITTED, 0),
        ("write", FITTED, 0),
        ("reform", "abolish", 1),
        ("write", REPORT, 0),
    ]
)
@example(
    steps=[
        ("delete", "gender", 0),
        ("delete", "person_weight", 0),
        ("delete", "household_weight", 0),
        ("reload", "later", 0),
    ]
)
def test_split_follows_each_person_after_a_sequence_of_changes(steps):
    sim = initial_simulation()
    check_components(sim)
    for action, name, choice in steps:
        d = min(sim.dataset.years)
        if action == "reform":
            year = d + choice
            dates = f"{year}-01-01.2100-12-31"
            reforms = {
                "timetable": {AGE_RULE: {dates: 792}},
                "rates": {BSP: {dates: 200}, NSP: {dates: 300}},
                "retype": new_pensions_from(year),
                "abolish": abolish("additional_state_pension", year=year),
            }
            if (
                name != "abolish"
                or "abolitions" not in sim.tax_benefit_system.parameters.gov.children
            ):
                sim.apply_reform(reforms[name])
        elif action == "sample":
            if recorded(sim, "household_weight") is None:
                sim.set_input("household_weight", d, np.ones(sim.persons.count))
            sim.subsample(n=2, seed=choice, time_period=d)
        elif action == "subset":
            keep = np.arange(sim.persons.count) == choice % sim.persons.count
            with (
                household_subset(sim, "pension_subset", keep) as subset,
                household_subset(fresh_control(sim), "control", keep) as reference,
            ):
                check_components(subset.simulation, reference.simulation)
        elif action == "reload":
            sim = reload_simulation(sim, name)
        else:
            edit(sim, action, name, choice)
        check_components(sim)
