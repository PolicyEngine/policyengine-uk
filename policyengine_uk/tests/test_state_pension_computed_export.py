"""Computed exports keep State Pension's three components coherent.

These are synthetic export/reload identities, not new policy rules. The 2024
cash oracle uses the existing GBP 169.50 basic weekly rate and 52-week year.
"""

import copy
import warnings

import numpy as np
import pandas as pd
import pytest
from policyengine_core.data_storage import OnDiskStorage
from policyengine_core.errors import ParameterNotFoundError
from policyengine_core.periods import period
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as CoreSimulation

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.input_dataframe import (
    DATA_YEAR_KEY,
    with_identifiers_in_each_year,
)
from policyengine_uk.model_api import MONTH, YEAR, Person, Variable
from policyengine_uk.tests.test_state_pension_components import year_dataset
from policyengine_uk.tests.test_state_pension_legal_split import pensioner
from policyengine_uk.utils.state_pension import StatePensionSplitIgnoredWarning

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

DATA_YEAR = 2024
BASIC = "basic_state_pension"
NEW = "new_state_pension"
ADDON = "additional_state_pension"
COMPONENTS = (BASIC, NEW, ADDON)
OVERLAPS = (
    "overlapping_state_pension",
    "carer_support_payment_overlapping_state_pension",
)
FLAT_SHARE = "state_pension_flat_share"
ADDON_BASE = "state_pension_addon_weekly_base"
USES_SPLIT = "state_pension_uses_split"
TOTAL = 8320.0
PARTS = (4407.0, 0.0, 3913.0)


def native_simulation(*, split=True, reform=None, mixed=False, weighted=True):
    """Existing native dataset fixture, with no supplied pension components."""
    people = [pensioner(75, 160)]
    inputs = {}
    if split:
        inputs = {
            FLAT_SHARE: 0.5,
            ADDON_BASE: 75.25,
            "state_pension_split_type": "BASIC",
        }
    if mixed:
        # 0.75 * 169.50 + 72.875 = GBP 200 a week for the second person.
        people.append(pensioner(75, 200))
        inputs = {
            FLAT_SHARE: [0.5, 0.75],
            ADDON_BASE: [75.25, 72.875],
            "state_pension_split_type": ["BASIC", "BASIC"],
        }
    data = year_dataset(people, DATA_YEAR, person_inputs=inputs)
    if mixed:
        data = UKSingleYearDataset(
            person=data.person,
            benunit=data.benunit,
            household=data.household,
            fiscal_year=DATA_YEAR,
            isa_income_contract={
                "version": 1,
                "representation": "additive",
                "projection": "additive",
            },
            savings_income_projection="obr_savings_income_2022_2025",
        )

    simulation_class = Microsimulation if weighted else Simulation
    simulation = simulation_class(
        dataset=UKMultiYearDataset(datasets=[data]),
        reform=reform,
    )
    # Construction can calculate benefits. The regression must start cold,
    # just like the reporter's reproducer, while retaining actual inputs.
    simulation.drop_computed_arrays()
    return simulation


def values(simulation, name, when=DATA_YEAR):
    return np.asarray(simulation.calculate(name, when)).copy()


def assert_same_pensions(original, reloaded, years=(DATA_YEAR,)):
    """Called only AFTER export, so it cannot hide a partial-cache regression."""
    for year in years:
        for name in (*COMPONENTS, "state_pension"):
            np.testing.assert_allclose(
                values(reloaded, name, year),
                values(original, name, year),
                atol=0.01,
                rtol=0,
            )


def computed_frame(simulation):
    return simulation.to_input_dataframe(include_computed_variables=True)


def cells(exported):
    """An export's amounts by column, named as in the frame."""
    if isinstance(exported, dict):
        return {
            f"{name}__{when}": amounts
            for name, periods in exported.items()
            for when, amounts in periods.items()
        }
    return {column: exported[column].tolist() for column in exported}


def as_frame(dictionary):
    return pd.DataFrame(cells(dictionary))


def dictionary_frame(simulation):
    """The computed input dictionary, as the frame a simulation loads."""
    return as_frame(simulation.to_input_dict(include_computed_variables=True))


def test_additional_only_export_keeps_the_native_8320_pension():
    original = native_simulation()
    # Do not calculate basic/new/the aggregate before exporting: that would
    # warm all three components and hide the bug.
    np.testing.assert_allclose(values(original, ADDON), [3913], atol=0.01, rtol=0)
    exported = computed_frame(original)
    reloaded = Microsimulation(dataset=exported)

    # On the broken route the reload pays 8320 basic + 3913 additional =
    # 12233. The coherent native split is 4407 basic + 3913 additional.
    np.testing.assert_allclose(
        values(reloaded, "state_pension"), [TOTAL], atol=0.01, rtol=0
    )
    np.testing.assert_allclose(
        values(original, "state_pension"), [TOTAL], atol=0.01, rtol=0
    )
    for name, amount in zip(COMPONENTS, PARTS):
        np.testing.assert_allclose(values(reloaded, name), [amount], atol=0.01, rtol=0)
        np.testing.assert_allclose(values(original, name), [amount], atol=0.01, rtol=0)


@pytest.mark.parametrize("first", [BASIC, NEW])
def test_other_partial_component_families_keep_their_original_parts(first):
    original = native_simulation()
    values(original, first)
    exported = computed_frame(original)
    reloaded = Microsimulation(dataset=exported)
    assert_same_pensions(original, reloaded)
    for name, amount in zip(COMPONENTS, PARTS):
        np.testing.assert_allclose(values(reloaded, name), [amount], atol=0.01, rtol=0)


def test_an_already_complete_family_keeps_all_exported_values():
    original = native_simulation()
    for name, amount in zip(COMPONENTS, PARTS):
        np.testing.assert_allclose(values(original, name), [amount], atol=0.01, rtol=0)
    exported = computed_frame(original)
    for name, amount in zip(COMPONENTS, PARTS):
        np.testing.assert_allclose(
            exported[f"{name}__{DATA_YEAR}"], [amount], atol=0.01, rtol=0
        )
    assert_same_pensions(original, Microsimulation(dataset=exported))


def test_without_a_supplied_split_the_existing_cap_split_round_trips():
    original = native_simulation(split=False)
    np.testing.assert_allclose(values(original, ADDON), [0], atol=0.01, rtol=0)
    exported = computed_frame(original)
    reloaded = Microsimulation(dataset=exported)
    assert_same_pensions(original, reloaded)
    np.testing.assert_allclose(
        values(reloaded, "state_pension"), [TOTAL], atol=0.01, rtol=0
    )


@pytest.mark.parametrize("first", COMPONENTS)
def test_a_dictionary_of_one_component_keeps_the_native_8320_pension(first):
    original = native_simulation()
    # Calculate one component only, as in the frame test above. With only the
    # additional pension in the dictionary, the reload pays 8320 + 3913 = 12233.
    values(original, first)
    exported = dictionary_frame(original)
    for name, amount in zip(COMPONENTS, PARTS):
        np.testing.assert_allclose(
            exported[f"{name}__{DATA_YEAR}"], [amount], atol=0.01, rtol=0
        )
    reloaded = Microsimulation(dataset=exported)
    np.testing.assert_allclose(
        values(reloaded, "state_pension"), [TOTAL], atol=0.01, rtol=0
    )
    assert_same_pensions(original, reloaded)


EXPORTS = [computed_frame, dictionary_frame]


class AdditionalFromTheYearBefore(Reform):
    def apply(self):
        class additional_state_pension(Variable):
            value_type = float
            entity = Person
            definition_period = YEAR

            def formula_2025(person, period, parameters):
                return person(ADDON, period.last_year)

        self.update_variable(additional_state_pension)


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize("first", [BASIC, NEW])
def test_completing_one_year_exports_no_part_of_the_year_before(export, first):
    original = native_simulation(reform=AdditionalFromTheYearBefore)
    values(original, first, DATA_YEAR + 1)
    # Working out 2025's additional pension calculates 2024's, and nothing else
    # of 2024's. On its own in the export, the reload would pay 8320 + 3913.
    exported = export(original)
    for name in COMPONENTS:
        assert f"{name}__{DATA_YEAR + 1}" in exported
        assert f"{name}__{DATA_YEAR}" not in exported
    reloaded = Microsimulation(dataset=exported, reform=AdditionalFromTheYearBefore)
    np.testing.assert_allclose(
        values(reloaded, "state_pension"), [TOTAL], atol=0.01, rtol=0
    )
    assert_same_pensions(original, reloaded, (DATA_YEAR, DATA_YEAR + 1))

    # Both years are calculated now, so a second export holds all their parts.
    again = export(original)
    for year in (DATA_YEAR, DATA_YEAR + 1):
        assert all(f"{name}__{year}" in again for name in COMPONENTS)
    reloaded = Microsimulation(dataset=again, reform=AdditionalFromTheYearBefore)
    assert_same_pensions(original, reloaded, (DATA_YEAR, DATA_YEAR + 1))


class AdditionalFromTheYearBeforeSinceTheDataYear(Reform):
    def apply(self):
        class additional_state_pension(Variable):
            value_type = float
            entity = Person
            definition_period = YEAR

            def formula_2024(person, period, parameters):
                return person(ADDON, period.last_year)

        self.update_variable(additional_state_pension)


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize("first", [BASIC, NEW])
def test_an_export_does_not_move_the_data_year_back(export, first):
    reform = AdditionalFromTheYearBeforeSinceTheDataYear
    original = native_simulation(reform=reform)
    values(original, first)
    # 2024's additional pension reads 2023. A value for 2023 in the dictionary
    # would make 2023 the reload's data year. It has no report, so every later
    # year's pension would be nil.
    exported = export(original)
    assert not [column for column in exported if column.endswith("__2023")]
    reloaded = Microsimulation(dataset=exported, reform=reform)
    assert min(reloaded.dataset.years) == DATA_YEAR
    # A redefined component sets the supplied split aside, so the whole GBP 160
    # is basic pension: 160 / 169.50 of the full rate, which is 176.45 in 2025.
    # 160 / 169.50 * 176.45 * 52 = 8661.14.
    for year, amount in ((DATA_YEAR, TOTAL), (DATA_YEAR + 1, 8661.14)):
        np.testing.assert_allclose(
            values(reloaded, "state_pension", year), [amount], atol=0.01, rtol=0
        )
    assert_same_pensions(original, reloaded, (DATA_YEAR, DATA_YEAR + 1))


def stored_periods(simulation):
    return {
        name: set(simulation.get_holder(name).get_known_branch_periods())
        for name in simulation.tax_benefit_system.variables
    }


@pytest.mark.parametrize("split", [True, False])
@pytest.mark.parametrize("first", COMPONENTS)
@pytest.mark.parametrize(
    "reform",
    [None, AdditionalFromTheYearBefore, AdditionalFromTheYearBeforeSinceTheDataYear],
)
def test_an_export_adds_the_pension_and_nothing_else(first, reform, split):
    original = native_simulation(reform=reform, split=split)
    for year in (DATA_YEAR, DATA_YEAR + 1):
        values(original, first, year)
    # Core's own computed export can store weights for the periods it reads.
    # From the second time on it stores nothing.
    CoreSimulation.to_input_dict(original, include_computed_variables=True)
    core_frame = with_identifiers_in_each_year(
        CoreSimulation.to_input_dataframe(original, include_computed_variables=True),
        original.tax_benefit_system,
    )
    core_dictionary = CoreSimulation.to_input_dict(
        original, include_computed_variables=True
    )
    before = stored_periods(original)
    frame = original.to_input_dataframe(include_computed_variables=True)
    dictionary = original.to_input_dict(include_computed_variables=True)
    assert stored_periods(original) == before

    for core, exported in (
        (cells(core_frame), cells(frame)),
        (cells(core_dictionary), cells(dictionary)),
    ):
        assert {column: exported[column] for column in core} == core
        years = {
            column.split("__")[1]
            for column in core
            if column.split("__")[0] in COMPONENTS
        }
        assert years >= {str(DATA_YEAR), str(DATA_YEAR + 1)}
        names = (*COMPONENTS, *((USES_SPLIT,) if split else ()))
        assert set(exported) - set(core) == {
            f"{name}__{when}" for when in years for name in names
        } - set(core)


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize("calculated", [(ADDON,), COMPONENTS])
def test_the_pension_that_overlaps_with_a_carer_benefit_survives(export, calculated):
    original = native_simulation()
    for name in calculated:
        values(original, name)
    reloaded = Microsimulation(dataset=export(original))
    # The report of GBP 160 a week is below the full rate, so all of it counts
    # as basic pension here, not only the GBP 4407 that the split gives.
    for name in OVERLAPS:
        for simulation in (original, reloaded):
            np.testing.assert_allclose(
                values(simulation, name), [TOTAL], atol=0.01, rtol=0
            )


class NeutralizedAdditional(Reform):
    def apply(self):
        self.neutralize_variable(ADDON)


def carer_with_a_split(export, reform=None, calculated=ADDON):
    """A pensioner with a supplied split and GBP 4,000 of Carer's Allowance
    before overlap: the simulation, and one loaded from its export."""
    original = native_simulation()
    original.set_input("carers_allowance_pre_overlap", DATA_YEAR, [4000])
    values(original, calculated)
    return original, Microsimulation(dataset=export(original), reform=reform)


ABOLISHED = {"gov.contrib.abolish_state_pension": True}


@pytest.mark.parametrize(
    "export", [Simulation.to_input_dataframe, computed_frame, dictionary_frame]
)
def test_abolishing_the_pension_after_a_reload_ends_its_overlap(export):
    # The pension of GBP 8,320 is more than the allowance, so none is paid.
    original, same_policy = carer_with_a_split(export)
    for simulation in (original, same_policy):
        assert values(simulation, "carers_allowance").tolist() == [0]
    # Without a pension nothing overlaps, and the whole GBP 4,000 is paid.
    _, abolished = carer_with_a_split(export, ABOLISHED)
    for name in ("state_pension", *OVERLAPS):
        assert values(abolished, name).tolist() == [0]
    assert values(abolished, "carers_allowance").tolist() == [4000]


@pytest.mark.parametrize("export", EXPORTS)
def test_a_component_neutralized_after_a_reload_leaves_the_overlap(export):
    # The second person's GBP 200 a week is GBP 30.50 above the full rate. The
    # split gives 0.75 * 169.50 * 52 = 6610.50 of basic pension, and all that
    # is left without the additional pension overlaps.
    original = native_simulation(mixed=True)
    values(original, ADDON)
    exported = export(original)
    assert exported[f"{USES_SPLIT}__{DATA_YEAR}"].tolist() == [True, True]
    reloaded = Microsimulation(dataset=exported, reform=NeutralizedAdditional)
    for name in ("state_pension", *OVERLAPS):
        np.testing.assert_allclose(
            values(reloaded, name), [4407, 6610.5], atol=0.01, rtol=0
        )


@pytest.mark.parametrize("export", EXPORTS)
def test_a_benefit_already_calculated_stays_as_exported(export):
    # Every exported value is a supplied one after a reload. The pension and the
    # allowance of nil that the simulation had calculated don't follow the reform.
    _, supplied = carer_with_a_split(export, ABOLISHED, calculated="carers_allowance")
    assert values(supplied, "state_pension").tolist() == [TOTAL]
    assert values(supplied, "carers_allowance").tolist() == [0]
    # The default frame holds only what was supplied, so it is worked out anew.
    _, anew = carer_with_a_split(
        Simulation.to_input_dataframe, ABOLISHED, calculated="carers_allowance"
    )
    assert values(anew, "state_pension").tolist() == [0]
    assert values(anew, "carers_allowance").tolist() == [4000]


AWARD = 9000.0
RATE = "gov.dwp.state_pension.{}_state_pension.amount"


def two_carers(calculated=COMPONENTS, years=(DATA_YEAR,), reform=None):
    """GBP 160 and GBP 200 a week, each with a supplied split and an award of
    GBP 9,000 of Carer's Allowance before overlap."""
    original = native_simulation(mixed=True, reform=reform)
    # A value for 2023 would make that the data year of a dictionary.
    for year in range(min(years), DATA_YEAR + 4):
        original.set_input("carers_allowance_pre_overlap", year, [AWARD, AWARD])
    for year in years:
        for name in calculated:
            values(original, name, year)
    return original


def reload_edited(exported, edits, by, reform=None):
    """Load an export with values changed in the frame or in the simulation."""
    declared = {DATA_YEAR_KEY: DATA_YEAR, **exported.attrs}
    exported = exported.copy()
    if by == "frame":
        for (name, year), amounts in edits.items():
            exported[f"{name}__{year}"] = amounts
    exported.attrs = declared
    reloaded = Microsimulation(dataset=exported, reform=reform)
    if by == "set_input":
        for (name, year), amounts in edits.items():
            reloaded.set_input(name, year, amounts)
    return reloaded


def assert_overlaps(simulation, amounts, year=DATA_YEAR):
    """The pension that overlaps, and what is left of the award after it."""
    for name in OVERLAPS:
        np.testing.assert_allclose(
            values(simulation, name, year), amounts, atol=0.02, rtol=0
        )
    np.testing.assert_allclose(
        values(simulation, "carers_allowance", year),
        np.maximum(AWARD - np.asarray(amounts), 0),
        atol=0.02,
        rtol=0,
    )


# Of GBP 8,320 and GBP 10,400 a year, the part up to the full rate of 169.50 * 52
# = GBP 8,814 overlaps. The split's own basic pension is half and three quarters
# of that rate. Additional pension doesn't overlap (SI 1979/597 reg 4(2)(f)).
UP_TO_FULL_RATE = (8320, 8814)
BASIC_PARTS = (4407, 6610.5)


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize("by", ["frame", "set_input"])
@pytest.mark.parametrize(
    ("edits", "expected"),
    [
        ({}, UP_TO_FULL_RATE),
        # A new amount for both. All of a GBP 5,000 basic pension overlaps, and
        # no more than that.
        ({ADDON: [1000, 1000]}, BASIC_PARTS),
        ({ADDON: [0, 0]}, BASIC_PARTS),
        ({BASIC: [5000, 5000]}, (5000, 5000)),
        ({BASIC: [0, 0]}, (0, 0)),
        # A new amount for one person leaves the other as exported.
        ({ADDON: [1000, 3789.5]}, (BASIC_PARTS[0], UP_TO_FULL_RATE[1])),
        ({BASIC: [4407, 5000]}, (UP_TO_FULL_RATE[0], 5000)),
        # New amounts with the same total.
        ({BASIC: [4320, 6400], ADDON: [4000, 4000]}, (4320, 6400)),
    ],
)
def test_a_component_replaced_after_a_reload_counts_in_the_overlap(
    export, by, edits, expected
):
    edits = {(name, DATA_YEAR): amounts for name, amounts in edits.items()}
    reloaded = reload_edited(export(two_carers((ADDON,))), edits, by)
    assert_overlaps(reloaded, expected)


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize("name", [BASIC, ADDON])
@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize(("pence", "follows_split"), [(1, True), (2, False)])
def test_an_exported_component_may_be_a_penny_out(
    export, name, sign, pence, follows_split
):
    exported = export(two_carers())
    amounts = exported[f"{name}__{DATA_YEAR}"] + sign * pence / 100
    reloaded = reload_edited(exported, {(name, DATA_YEAR): amounts}, "frame")
    parts = np.asarray(BASIC_PARTS) + (sign * pence / 100 if name == BASIC else 0)
    pension = np.asarray((8320, 10400)) + sign * pence / 100
    # The cap split's share of the pension overlaps: all of the first person's,
    # and 8814 / 10400 of the second's.
    whole = pension * [1, 8814 / 10400]
    assert_overlaps(reloaded, whole if follows_split else parts)


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize("weekly", [0, 100, 200])
def test_a_new_basic_rate_after_a_reload_leaves_the_exported_parts(export, weekly):
    rate = {RATE.format("basic"): {"2024-01-01.2100-12-31": weekly}}
    # The pension stays as exported. The split would now give another basic
    # pension, so the exported one overlaps, as any supplied one does.
    reloaded = Microsimulation(dataset=export(two_carers()), reform=rate)
    np.testing.assert_allclose(
        values(reloaded, "state_pension"), [8320, 10400], atol=0.01, rtol=0
    )
    assert_overlaps(reloaded, BASIC_PARTS)
    # With the reform in the simulation from the start, the export agrees with
    # it: a pension worked out at the new rate, and its overlap.
    original = two_carers(reform=rate)
    again = Microsimulation(dataset=export(original), reform=rate)
    share = np.asarray([160 / 169.5, 1])
    flat = weekly * 52 * np.asarray([0.5, 0.75])
    pension = flat + [3913, 3789.5]
    above = np.asarray([0, 30.5]) * 52
    if weekly:
        overlap = pension * share * weekly * 52 / (share * weekly * 52 + above)
    else:
        # Nothing is up to a full rate of nil. The first person's report is all
        # below the rate it was made at, so no part of it is additional pension.
        overlap = pension * [1, 0]
    for simulation in (original, again):
        np.testing.assert_allclose(
            values(simulation, "state_pension"), pension, atol=0.01, rtol=0
        )
        assert_overlaps(simulation, overlap)


@pytest.mark.parametrize("export", EXPORTS)
def test_a_later_pension_age_after_a_reload_leaves_the_exported_parts(export):
    # Men who reach State Pension age at 80 have no pension at 75, so the split
    # no longer gives these components. They stay, and count as they stand.
    age = {"gov.dwp.state_pension.age.male.age": {"1995-07-19.2100-12-31": 80 * 12}}
    original = two_carers(reform=age)
    assert values(original, "state_pension").tolist() == [0, 0]
    reloaded = Microsimulation(dataset=export(two_carers()), reform=age)
    assert_overlaps(reloaded, BASIC_PARTS)


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize(("kind", "changes"), [("basic", True), ("new", False)])
@pytest.mark.parametrize("start", [DATA_YEAR, DATA_YEAR + 1])
def test_the_split_under_the_reform_decides_for_each_year(export, kind, changes, start):
    # By 2026 a man of 75 would have the new State Pension.
    years = (DATA_YEAR - 1, DATA_YEAR, DATA_YEAR + 1)
    original = two_carers(years=years)
    exported = export(original)
    exported.attrs[DATA_YEAR_KEY] = DATA_YEAR
    rate = {RATE.format(kind): {f"{start}-01-01.2100-12-31": 190}}
    reloaded = Microsimulation(dataset=exported, reform=rate)
    for year in years:
        # Both have the basic pension, so only its rate can change what the
        # split gives, from the year that the reform starts.
        moved = changes and year >= start
        source = BASIC if moved else OVERLAPS[0]
        assert_overlaps(reloaded, values(original, source, year), year)


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize("calculated", [(ADDON,), COMPONENTS])
def test_other_years_after_a_reload_match_the_original(export, calculated):
    # 2024 and 2026 are in the export, and the model works 2025 and 2027 out.
    original = two_carers(calculated, (DATA_YEAR, DATA_YEAR + 2))
    reloaded = Microsimulation(dataset=export(original))
    for year in range(DATA_YEAR, DATA_YEAR + 4):
        assert_same_pensions(original, reloaded, (year,))
        assert_overlaps(reloaded, values(original, OVERLAPS[0], year), year)


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize("by", ["frame", "set_input"])
def test_a_second_export_keeps_what_was_entered(export, by):
    edits = {(ADDON, DATA_YEAR): [1000, 3789.5]}
    first = reload_edited(export(two_carers()), edits, by)
    second = Microsimulation(dataset=export(first))
    third = Microsimulation(dataset=export(second))
    for simulation in (first, second, third):
        np.testing.assert_allclose(
            values(simulation, ADDON), [1000, 3789.5], atol=0.01, rtol=0
        )
        np.testing.assert_allclose(
            values(simulation, "state_pension"), [5407, 10400], atol=0.01, rtol=0
        )
        # The second person's pension is still the split's.
        assert_overlaps(simulation, (BASIC_PARTS[0], UP_TO_FULL_RATE[1]))


@pytest.mark.parametrize("export", EXPORTS)
def test_an_edit_in_a_branch_stays_in_the_branch(export):
    reloaded = Microsimulation(dataset=export(two_carers()))
    before = stored_periods(reloaded)
    assert_overlaps(reloaded, UP_TO_FULL_RATE)
    branch = reloaded.get_branch("edited")
    branch.set_input(BASIC, DATA_YEAR, [5000, 6610.5])
    expected = (5000, UP_TO_FULL_RATE[1])
    assert_overlaps(branch, expected)
    assert_overlaps(branch.get_branch("inner"), expected)
    assert_overlaps(reloaded, UP_TO_FULL_RATE)
    assert_overlaps(reloaded.get_branch("other"), UP_TO_FULL_RATE)
    assert_overlaps(Microsimulation(dataset=export(branch)), expected)
    # Checking the components against the split loses none of what was loaded.
    after = stored_periods(reloaded)
    assert all(before[name] <= after[name] for name in before)


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize("by", ["frame", "set_input"])
@pytest.mark.parametrize(
    "edits",
    [
        # The components stay as exported and are no longer what the report, the
        # split or the person's age gives.
        {"state_pension_reported": [5200, 5200]},
        {FLAT_SHARE: [0.4, 0.4]},
        {ADDON_BASE: [10, 10]},
        {"age": [60, 60], "date_of_birth": [19640706, 19640706]},
        {"is_SP_age": [False, False]},
        {"state_pension_age": [80, 80]},
        # A share above one raises no error where the components are supplied.
        {FLAT_SHARE: [2, 2]},
        {USES_SPLIT: [False, False]},
    ],
    ids=lambda edits: next(iter(edits)),
)
def test_a_new_input_leaves_the_exported_components_to_count(export, by, edits):
    edits = {(name, DATA_YEAR): amounts for name, amounts in edits.items()}
    reloaded = reload_edited(export(two_carers()), edits, by)
    assert_overlaps(reloaded, BASIC_PARTS)


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize(
    ("year", "supplied", "pension_type", "missing", "left_out"),
    [
        # No rule for State Pension age: nothing but the supplied part.
        (1990, ADDON, None, "gov.dwp.state_pension.age", (BASIC, NEW)),
        # No September CPI index before 2010, so no additional pension.
        (2005, BASIC, None, "september_cpi_uprating", (ADDON,)),
        # No full rate of the new State Pension before 2015.
        (2005, BASIC, "NEW", "new_state_pension.amount", (NEW, ADDON)),
    ],
)
def test_a_year_without_parameters_still_exports_what_was_supplied(
    export, year, supplied, pension_type, missing, left_out
):
    original = native_simulation(split=False, weighted=False)
    original.set_input(supplied, year, [100])
    if pension_type:
        original.set_input("state_pension_type", year, np.array([pension_type]))
    with pytest.raises(ParameterNotFoundError, match=missing):
        values(original, left_out[0], year)
    exported = export(original)
    assert exported[f"{supplied}__{year}"].tolist() == [100]
    assert {name for name in COMPONENTS if f"{name}__{year}" not in exported} == set(
        left_out
    )


@pytest.mark.parametrize("export", EXPORTS)
def test_early_data_still_export_what_was_supplied_for_a_later_year(export):
    # In 2020 this person has a new State Pension, which had no full rate in
    # 2012 to work out their share of it from.
    data = year_dataset([pensioner(66, 60)], 2012)
    original = Simulation(dataset=UKMultiYearDataset(datasets=[data]))
    original.set_input(BASIC, 2020, [1000])
    for name in (NEW, ADDON):
        with pytest.raises(ParameterNotFoundError, match="new_state_pension.amount"):
            values(original, name, 2020)
    exported = export(original)
    assert [column for column in exported if column.split("__")[0] in COMPONENTS] == [
        f"{BASIC}__2020"
    ]
    assert exported[f"{BASIC}__2020"].tolist() == [1000]


@pytest.mark.parametrize("calculated", [(ADDON,), COMPONENTS])
def test_a_dictionary_with_the_wrong_data_year_keeps_the_overlap(calculated):
    # GBP 160 and GBP 200.25 a week, the second with the age addition of 25p, and
    # a person who gets that addition only.
    data = year_dataset(
        [pensioner(75, 160), pensioner(85, 200.25), pensioner(85, 0.25)],
        DATA_YEAR,
        person_inputs={
            FLAT_SHARE: [0.5, 0.75, 0],
            ADDON_BASE: [75.25, 72.875, 0],
            "state_pension_split_type": ["BASIC", "BASIC", "NOT_SUPPLIED"],
        },
    )
    original = Microsimulation(dataset=UKMultiYearDataset(datasets=[data]))
    original.drop_computed_arrays()
    original.set_input("carers_allowance_pre_overlap", DATA_YEAR, [4000] * 3)
    values(original, "is_SP_age", DATA_YEAR - 1)
    for name in calculated:
        values(original, name)
        values(original, name, DATA_YEAR + 3)
    # The reload takes 2023, which has no report, as the data year.
    exported = dictionary_frame(original)
    reloaded = Microsimulation(dataset=exported)
    assert min(reloaded.dataset.years) == DATA_YEAR - 1
    # The full rate of 169.50 * 52 = GBP 8,814 caps the second person's overlap,
    # and only Carer Support Payment's counts the GBP 13 of age addition.
    expected = {
        "state_pension": [8320, 10413, 13],
        OVERLAPS[0]: [8320, 8814, 0],
        OVERLAPS[1]: [8320, 8827, 13],
        "carers_allowance": [0, 0, 4000],
    }
    for name, amounts in expected.items():
        np.testing.assert_allclose(values(original, name), amounts, atol=0.01, rtol=0)
        # The third person's whole report is the age addition. Without the report,
        # and with no component to show a pension, the reload pays none.
        np.testing.assert_allclose(
            values(reloaded, name)[:2], amounts[:2], atol=0.01, rtol=0
        )
    assert values(reloaded, "state_pension")[2] == 0
    for name in OVERLAPS:
        np.testing.assert_allclose(
            values(reloaded, name, DATA_YEAR + 3)[:2],
            values(original, name, DATA_YEAR + 3)[:2],
            atol=0.01,
            rtol=0,
        )
    # A component replaced by hand counts here as well.
    exported[f"{BASIC}__{DATA_YEAR}"] = [4407, 5000, 0]
    edited = Microsimulation(dataset=exported)
    np.testing.assert_allclose(
        values(edited, OVERLAPS[0]), [8320, 5000, 0], atol=0.01, rtol=0
    )


class AdditionalThatFails(Reform):
    def apply(self):
        class additional_state_pension(Variable):
            value_type = float
            entity = Person
            definition_period = YEAR

            def formula_2024(person, period, parameters):
                return None + person("age", period)

        self.update_variable(additional_state_pension)


@pytest.mark.parametrize("export", EXPORTS)
def test_an_error_in_a_reform_is_raised_and_not_left_out(export):
    # Without the additional pension the export would hold part of a pension.
    original = native_simulation(reform=AdditionalThatFails)
    values(original, BASIC)
    with pytest.raises(TypeError):
        export(original)


def additional_pension_from(calculation):
    """A reform whose additional State Pension is ``calculation``'s result."""

    class additional_state_pension(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            return calculation(person, period, parameters)

    class RedefinedPension(Reform):
        def apply(self):
            self.update_variable(additional_state_pension)

    return RedefinedPension


def broken(person, period, parameters):
    raise TypeError("fault in reform")


def reads_a_rate_that_1990_lacks(person, period, parameters):
    rate = parameters(period).gov.dwp.state_pension.basic_state_pension.amount
    return person.filled_array(rate)


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize(
    ("calculation", "error", "message"),
    [
        (broken, TypeError, "fault in reform"),
        (reads_a_rate_that_1990_lacks, ParameterNotFoundError, "basic_state_pension"),
    ],
)
def test_an_error_in_a_reform_is_raised_in_an_early_year_too(
    export, calculation, error, message
):
    # The model lacks parameters for 1990, but this error isn't about its own
    # formulas. Leaving the amount out would hide the fault.
    original = native_simulation(
        split=False, weighted=False, reform=additional_pension_from(calculation)
    )
    original.set_input(BASIC, 1990, [1000])
    original.set_input(NEW, 1990, [0])
    with pytest.raises(error, match=message):
        values(original, ADDON, 1990)
    with pytest.raises(error, match=message):
        export(original)


def earnings_after_pension_age(simulation, period):
    """Two amounts of a branch: one it works out and stores, and one input."""
    return simulation.calculate("is_SP_age", period) * simulation.calculate(
        "employment_income", period
    )


def of_a_branch(person, period, parameters):
    return earnings_after_pension_age(person.simulation.get_branch("scenario"), period)


def of_a_branch_of_a_branch(person, period, parameters):
    scenario = person.simulation.get_branch("scenario")
    return earnings_after_pension_age(scenario.get_branch("inner"), period)


def of_the_parents_other_branch(person, period, parameters):
    simulation = person.simulation
    if simulation.branch_name == "exported":
        simulation = simulation.parent_branch
    return earnings_after_pension_age(simulation.get_branch("scenario"), period)


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize(
    "calculation", [of_a_branch, of_a_branch_of_a_branch, of_the_parents_other_branch]
)
def test_a_reform_that_reads_a_named_branch_finds_its_inputs(export, calculation):
    reform = additional_pension_from(calculation)
    original = root = native_simulation(split=False, reform=reform)
    branches = [root.get_branch("scenario")]
    if calculation is of_a_branch_of_a_branch:
        branches.append(branches[0].get_branch("inner"))
    if calculation is of_the_parents_other_branch:
        original = root.get_branch("exported")
    branches[-1].set_input("employment_income", DATA_YEAR, [1000])
    values(original, BASIC)
    # Core's own export can store weights, so let it do that first.
    CoreSimulation.to_input_dict(original, include_computed_variables=True)
    simulations = [root, original, *branches]
    held = [dict(simulation.branches) for simulation in simulations]
    before = [stored_periods(simulation) for simulation in simulations]

    exported = export(original)
    # The branch pays GBP 1,000. A new branch without its input would pay nil.
    assert exported[f"{ADDON}__{DATA_YEAR}"].tolist() == [1000]
    assert [dict(simulation.branches) for simulation in simulations] == held
    assert [stored_periods(simulation) for simulation in simulations] == before

    reloaded = Microsimulation(dataset=exported, reform=reform)
    for simulation in (original, reloaded):
        np.testing.assert_allclose(
            values(simulation, "state_pension"), [TOTAL + 1000], atol=0.01, rtol=0
        )


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize("calculated", [(ADDON,), COMPONENTS])
def test_an_export_uses_an_input_changed_after_the_calculation(export, calculated):
    original = native_simulation(split=False)
    for name in calculated:
        values(original, name)
    # GBP 100 a week in place of 160, with nothing calculated since.
    original.set_input("state_pension_reported", DATA_YEAR, [5200])
    reloaded = Microsimulation(dataset=export(original))
    np.testing.assert_allclose(
        values(reloaded, "state_pension"), [5200], atol=0.01, rtol=0
    )
    assert_same_pensions(original, reloaded)


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize("first", COMPONENTS)
def test_a_part_the_simulation_does_not_store_is_exported(export, first):
    # Leave each set of the other parts out of the cache in turn.
    second, third = (name for name in COMPONENTS if name != first)
    for unstored in ([second], [third], [second, third]):
        original = native_simulation()
        original.opt_out_cache = True
        original.tax_benefit_system.cache_blacklist = unstored
        values(original, first)
        exported = export(original)
        for name in unstored:
            assert not original.get_holder(name).get_known_periods()
        original.opt_out_cache = False
        original.tax_benefit_system.cache_blacklist = None
        # Without the basic pension, the reload pays 8320 + 3913 = 12233.
        for name, amount in zip(COMPONENTS, PARTS):
            np.testing.assert_allclose(
                exported[f"{name}__{DATA_YEAR}"], [amount], atol=0.01, rtol=0
            )
        reloaded = Microsimulation(dataset=exported)
        np.testing.assert_allclose(
            values(reloaded, "state_pension"), [TOTAL], atol=0.01, rtol=0
        )


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize("year", [DATA_YEAR - 1, DATA_YEAR, DATA_YEAR + 2])
def test_a_part_of_any_year_reloads_with_the_data_year_declared(export, year):
    original = native_simulation()
    values(original, ADDON, year)
    exported = export(original)
    # A dictionary has no place for the data year, so the frame made from it
    # must say it when the simulation has stored a value for an earlier year.
    exported.attrs[DATA_YEAR_KEY] = DATA_YEAR
    assert all(f"{name}__{year}" in exported for name in COMPONENTS)
    reloaded = Microsimulation(dataset=exported)
    assert_same_pensions(original, reloaded, range(DATA_YEAR - 1, DATA_YEAR + 4))


@pytest.mark.parametrize("export", EXPORTS)
def test_an_export_does_not_repeat_the_ignored_split_warning(export):
    original = native_simulation()
    # A report of GBP 100 a week doesn't match the split of GBP 160.
    original.set_input("state_pension_reported", DATA_YEAR, [5200])
    with pytest.warns(StatePensionSplitIgnoredWarning):
        values(original, ADDON)
    with warnings.catch_warnings():
        warnings.simplefilter("error", StatePensionSplitIgnoredWarning)
        exported = export(original)
    assert exported[f"{BASIC}__{DATA_YEAR}"].tolist() == [5200]


def test_only_the_default_frame_keeps_the_report_for_a_new_calculation():
    original = native_simulation()
    values(original, ADDON)
    rate = {
        "gov.dwp.state_pension.basic_state_pension.amount": {
            "2024-01-01.2100-12-31": 200
        }
    }
    # Half of GBP 200 a week and the GBP 3913 of additional pension.
    recalculated = Microsimulation(dataset=original.to_input_dataframe(), reform=rate)
    np.testing.assert_allclose(
        values(recalculated, "state_pension"), [9113], atol=0.01, rtol=0
    )
    supplied = Microsimulation(dataset=computed_frame(original), reform=rate)
    np.testing.assert_allclose(
        values(supplied, "state_pension"), [TOTAL], atol=0.01, rtol=0
    )
    # Core's default dictionary leaves out variables that have a formula, so the
    # report is lost, and the pension with it.
    defaults = original.to_input_dict()
    assert not {"state_pension_reported", FLAT_SHARE, ADDON_BASE} & set(defaults)
    without_report = Microsimulation(dataset=as_frame(defaults))
    np.testing.assert_array_equal(values(without_report, "state_pension"), [0])


def test_a_dictionary_adds_no_component_when_none_was_calculated():
    original = native_simulation()
    exported = original.to_input_dict(include_computed_variables=True)
    assert not set(COMPONENTS) & set(exported)


def test_the_default_dictionary_reads_inputs_without_calculating(monkeypatch):
    original = native_simulation()
    expected = original.to_input_dict()
    values(original, ADDON)

    def no_calculation(*args, **kwargs):
        pytest.fail("the default supplied-only export must not calculate")

    monkeypatch.setattr(original, "calculate", no_calculation)
    exported = original.to_input_dict()
    assert exported == expected
    assert not set(COMPONENTS) & set(exported)


def test_a_genuine_component_override_remains_authoritative():
    original = native_simulation()
    original.set_input(BASIC, DATA_YEAR, [1000])
    np.testing.assert_allclose(values(original, ADDON), [0], atol=0.01, rtol=0)
    recorded = set(original._user_input_keys)
    exported = computed_frame(original)
    reloaded = Microsimulation(dataset=exported)
    assert original._user_input_keys == recorded
    assert exported[f"{BASIC}__{DATA_YEAR}"].tolist() == [1000]
    assert_same_pensions(original, reloaded)
    np.testing.assert_allclose(
        values(reloaded, "state_pension"), [1000], atol=0.01, rtol=0
    )


def test_default_export_still_reads_only_inputs_without_completing_caches(monkeypatch):
    original = native_simulation()
    expected = original.to_input_dataframe()
    attributes = copy.deepcopy(expected.attrs)
    values(original, ADDON)

    def no_calculation(*args, **kwargs):
        pytest.fail("the default supplied-only export must not calculate")

    monkeypatch.setattr(original, "calculate", no_calculation)
    exported = original.to_input_dataframe()
    pd.testing.assert_frame_equal(exported, expected)
    assert exported.attrs == attributes
    assert all(f"{name}__{DATA_YEAR}" not in exported for name in COMPONENTS)


def test_partial_families_in_each_materialized_year_round_trip():
    original = native_simulation()
    years = (DATA_YEAR, DATA_YEAR + 1)
    for year in years:
        values(original, ADDON, year)
    exported = computed_frame(original)
    reloaded = Microsimulation(dataset=exported)
    assert_same_pensions(original, reloaded, years)
    for year in years:
        assert all(f"{name}__{year}" in exported for name in COMPONENTS)


def test_public_spanning_component_input_keeps_its_exact_extent():
    # A public wide input is stored at that extent, not divided into annual
    # arrays. Use the unweighted API: Microsimulation's weight lookup rejects
    # this wide period independently of the component-export repair.
    original = native_simulation(weighted=False)
    when = period("year:2024:2")
    original.set_input(BASIC, when, [2000])
    holder = original.get_holder(BASIC)
    assert holder.get_array(when, original.branch_name).tolist() == [2000]
    for year in (DATA_YEAR, DATA_YEAR + 1):
        assert holder.get_array(period(year), original.branch_name) is None

    exported = computed_frame(original)
    reloaded = Simulation(dataset=exported)
    assert exported[f"{BASIC}__{when}"].tolist() == [2000]
    assert reloaded.get_holder(BASIC).get_array(
        when, reloaded.branch_name
    ).tolist() == [2000]
    for year in (DATA_YEAR, DATA_YEAR + 1):
        assert all(f"{name}__{year}" not in exported for name in COMPONENTS)
    assert f"{ADDON}__{when}" not in exported
    assert f"{NEW}__{when}" not in exported


@pytest.mark.parametrize(
    ("cached_period", "is_exported"),
    [("year:2024:2", True), ("2024-06", False)],
)
def test_opaque_noncomputable_cache_extents_keep_existing_exportability(
    cached_period, is_exported
):
    original = native_simulation(split=False, weighted=False)
    when = period(cached_period)
    # This is deliberately a raw-cache compatibility control, separate from
    # the native cash regression. Core can export a cached wide extent without
    # being able to calculate a missing YEAR sibling at that extent.
    holder = original.get_holder(ADDON)
    holder._memory_storage.put(
        np.array([123.0], dtype=np.float32),
        when,
        original.branch_name,
        derived=True,
    )
    exported = computed_frame(original)
    column = f"{ADDON}__{when}"
    assert (column in exported) is is_exported
    if is_exported:
        assert exported[column].tolist() == [123]
    assert f"{BASIC}__{when}" not in exported
    assert f"{NEW}__{when}" not in exported
    np.testing.assert_array_equal(holder.get_array(when, original.branch_name), [123])


@pytest.mark.parametrize("export", EXPORTS)
@pytest.mark.parametrize("clear_fast_cache", [False, True])
def test_a_disk_only_calculated_component_gets_a_coherent_export(
    clear_fast_cache, export, tmp_path
):
    original = native_simulation()
    np.testing.assert_allclose(values(original, ADDON), [3913], atol=0.01, rtol=0)
    holder = original.get_holder(ADDON)
    queried = period(DATA_YEAR)
    # Move only the actual calculated component, retaining its derived mark.
    # A global disk configuration would exercise the unrelated stored-draw
    # limitation (Core #526), rather than this export/storage contract.
    assert holder._memory_storage.is_derived(queried, original.branch_name)
    native_array = holder._memory_storage.get(queried, original.branch_name).copy()
    holder._disk_storage = OnDiskStorage(str(tmp_path), preserve_storage_dir=True)
    holder._disk_storage.put(native_array, queried, original.branch_name, derived=True)
    holder._memory_storage.delete(queried, original.branch_name)
    assert holder._disk_storage.has(queried, original.branch_name)
    assert holder._disk_storage.is_derived(queried, original.branch_name)
    assert not holder._memory_storage.has(queried, original.branch_name)
    assert (ADDON, original.branch_name, queried) not in original._user_input_keys
    assert all(
        other._disk_storage is None
        for population in original.populations.values()
        for other in population._holders.values()
        if other is not holder
    )
    if clear_fast_cache:
        original._fast_cache.pop((ADDON, queried), None)
    exported = export(original)
    reloaded = Microsimulation(dataset=exported)
    assert_same_pensions(original, reloaded)
    np.testing.assert_allclose(
        values(reloaded, "state_pension"), [TOTAL], atol=0.01, rtol=0
    )


@pytest.mark.parametrize("depth", [1, 2])
def test_branch_export_uses_its_view_not_an_unrelated_siblings_component(depth):
    parent = native_simulation()
    sibling = parent.get_branch("unrelated")
    sibling.set_input(ADDON, DATA_YEAR + 2, [777])
    chosen = parent.get_branch("chosen")
    chosen.set_input("employment_income", DATA_YEAR, [1234])
    if depth == 2:
        chosen = chosen.get_branch("nested")
    values(chosen, ADDON)
    parent_inputs = parent.to_input_dataframe()
    sibling_inputs = sibling.to_input_dataframe()

    exported = computed_frame(chosen)
    reloaded = Microsimulation(dataset=exported)
    assert_same_pensions(chosen, reloaded, (DATA_YEAR, DATA_YEAR + 2))
    assert exported[f"employment_income__{DATA_YEAR}"].tolist() == [1234]
    assert not np.array_equal(values(chosen, ADDON, DATA_YEAR + 2), [777])
    assert values(sibling, ADDON, DATA_YEAR + 2).tolist() == [777]
    pd.testing.assert_frame_equal(parent.to_input_dataframe(), parent_inputs)
    pd.testing.assert_frame_equal(sibling.to_input_dataframe(), sibling_inputs)


def test_mixed_people_keep_their_own_split_ids_inputs_and_export_metadata():
    original = native_simulation(mixed=True)
    original.set_input("employment_income", DATA_YEAR, [1234, 5678])
    values(original, ADDON)
    inputs = original.to_input_dataframe()
    attributes = copy.deepcopy(inputs.attrs)
    recorded = set(original._user_input_keys)
    exported = computed_frame(original)
    reloaded = Microsimulation(dataset=exported)

    assert len(exported) == 2
    assert exported[f"person_id__{DATA_YEAR}"].tolist() == [0, 1]
    assert exported[f"person_benunit_id__{DATA_YEAR}"].tolist() == [0, 1]
    assert exported[f"person_household_id__{DATA_YEAR}"].tolist() == [0, 1]
    assert exported[f"employment_income__{DATA_YEAR}"].tolist() == [1234, 5678]
    assert exported.attrs == attributes
    assert exported.attrs["policyengine_uk.savings_income_projection"] == (
        "obr_savings_income_2022_2025"
    )
    assert exported.attrs["policyengine_uk.isa_income_contract"]["years"]["2024"] == {
        "version": 1,
        "representation": "additive",
        "projection": "additive",
    }
    assert original._user_input_keys == recorded
    assert_same_pensions(original, reloaded)
    np.testing.assert_allclose(
        values(reloaded, "state_pension"), [TOTAL, 10400], atol=0.01, rtol=0
    )


@pytest.mark.parametrize("export", EXPORTS)
def test_population_axes_keep_each_replicated_pension_and_identifier(export):
    original = Simulation(
        situation={
            "people": {
                "pensioner": {
                    "age": {DATA_YEAR: 75},
                    "gender": {DATA_YEAR: "MALE"},
                    "months_since_last_birthday": {DATA_YEAR: 3},
                    "state_pension_reported": {DATA_YEAR: TOTAL},
                    FLAT_SHARE: {DATA_YEAR: 0.5},
                    ADDON_BASE: {DATA_YEAR: 75.25},
                    "state_pension_split_type": {DATA_YEAR: "BASIC"},
                }
            },
            "benunits": {"family": {"members": ["pensioner"]}},
            "households": {
                "home": {
                    "members": ["pensioner"],
                    "region": {DATA_YEAR: "LONDON"},
                }
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "count": 3,
                        "min": 0,
                        "max": 1000,
                        "period": str(DATA_YEAR),
                    }
                ]
            ],
        }
    )
    # Situations do not store the identifier variables automatically. These
    # one-person, one-family, one-home axes need explicit unique frame IDs.
    assert all(population.count == 3 for population in original.populations.values())
    identifiers = np.arange(3, dtype=np.int64)
    for name in (
        "person_id",
        "person_benunit_id",
        "person_household_id",
        "benunit_id",
        "household_id",
    ):
        original.set_input(name, DATA_YEAR, identifiers)
    original.drop_computed_arrays()
    values(original, ADDON)
    exported = export(original)
    reloaded = Simulation(dataset=exported)
    assert len(exported) == 3
    np.testing.assert_array_equal(
        exported[f"person_id__{DATA_YEAR}"],
        values(original, "person_id"),
    )
    assert_same_pensions(original, reloaded)
    np.testing.assert_allclose(
        values(reloaded, "state_pension"), [TOTAL] * 3, atol=0.01, rtol=0
    )


class RedefinedAdditional(Reform):
    def apply(self):
        class additional_state_pension(Variable):
            value_type = float
            entity = Person
            definition_period = YEAR

            def formula(person, period, parameters):
                return person.filled_array(1000)

        self.update_variable(additional_state_pension)


@pytest.mark.parametrize(
    "reform",
    [NeutralizedAdditional, RedefinedAdditional],
    ids=["neutralized", "redefined"],
)
def test_component_reforms_keep_the_native_reformed_values_on_reload(reform):
    original = native_simulation(reform=reform)
    values(original, ADDON)
    exported = computed_frame(original)
    reloaded = Microsimulation(dataset=exported, reform=reform)
    assert_same_pensions(original, reloaded)


@pytest.mark.parametrize(
    ("reform", "expected"),
    [
        ({"gov.contrib.abolish_state_pension": True}, 0),
        ({"gov.contrib.cec.state_pension_increase": 0.1}, 9152),
    ],
    ids=["abolished", "increased"],
)
def test_aggregate_contribution_reforms_still_apply_to_the_component_sum(
    reform, expected
):
    original = native_simulation(reform=reform)
    values(original, ADDON)
    exported = computed_frame(original)
    reloaded = Microsimulation(dataset=exported, reform=reform)
    # No supplied aggregate override is used to make this comparison pass.
    np.testing.assert_allclose(
        values(original, "state_pension"), [expected], atol=0.01, rtol=0
    )
    np.testing.assert_allclose(
        values(reloaded, "state_pension"), [expected], atol=0.01, rtol=0
    )
    assert_same_pensions(original, reloaded)


def test_a_removed_component_name_does_not_break_remaining_variable_exports():
    original = native_simulation(split=False)
    original.set_input(ADDON, DATA_YEAR, [123])
    original.tax_benefit_system.variables.pop(BASIC)
    exported = computed_frame(original)
    assert exported[f"{ADDON}__{DATA_YEAR}"].tolist() == [123]
    assert all(not column.startswith(f"{BASIC}__") for column in exported)


class MonthlyBasic(Reform):
    def apply(self):
        class basic_state_pension(Variable):
            value_type = float
            entity = Person
            definition_period = MONTH

            def formula(person, period, parameters):
                return person.filled_array(100)

        self.update_variable(basic_state_pension)


def test_a_monthly_redefinition_is_not_newly_calculated_for_a_year():
    original = native_simulation(split=False)
    original.apply_reform(MonthlyBasic)
    original.drop_computed_arrays()
    values(original, ADDON)
    np.testing.assert_allclose(
        values(original, BASIC, "2024-06"), [100], atol=0.01, rtol=0
    )
    exported = computed_frame(original)
    assert exported[f"{BASIC}__2024-06"].tolist() == [100]
    assert f"{BASIC}__{DATA_YEAR}" not in exported
    assert exported[f"{ADDON}__{DATA_YEAR}"].tolist() == [0]
