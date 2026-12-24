"""Check assessed Category D source selection and model coverage.

YAML covers fixed financial and eligibility outputs. Python covers exceptions,
source changes, reset and subset operations through the public Simulation API.
Future rates remain projections.
"""

import warnings
from copy import deepcopy

import numpy as np
import pytest
from policyengine_core.periods import period

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.system import system
from policyengine_uk.tests.test_state_pension_components import calculate, year_dataset
from policyengine_uk.tests.test_state_pension_legal_split import pensioner
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.state_pension import StatePensionSplitIgnoredWarning
from policyengine_uk.utils.supplied_inputs import supplied_input


@pytest.fixture(scope="module", autouse=True)
def reuse_country_model():
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "policyengine_uk.simulation.CountryTaxBenefitSystem", system.clone
        )
        yield


def pension_situation(year, assessed):
    return {
        "people": {
            "person1": {
                "age": {year: 82},
                "gender": {year: "MALE"},
                "state_pension_use_assessed_category_d": {year: assessed},
                "category_d_state_pension_assessed_conditions_met": {year: True},
            },
            # The mode is per person. One selected person must be enough to
            # reject the unsupported year; an unselected neighbour cannot
            # turn an array-wide check into an all-people condition.
            "person2": {"age": {year: 82}, "gender": {year: "MALE"}},
        },
        "benunits": {
            "benunit1": {"members": ["person1"]},
            "benunit2": {"members": ["person2"]},
        },
        "households": {
            "household1": {"members": ["person1"]},
            "household2": {"members": ["person2"]},
        },
    }


@pytest.mark.parametrize("year", [2025])
def test_assessed_category_d_rejects_unsupported_model_year(year):
    """Do not backdate the first supported 2026-27 award."""
    # Construction can eagerly calculate benefit dependencies. Cover both
    # public entry stages so an early, correct rejection is also asserted.
    with pytest.raises(ValueError, match="2026"):
        simulation = Simulation(situation=pension_situation(year, assessed=True))
        simulation.calculate("category_d_state_pension", year)


@pytest.mark.parametrize("year", [2025, 2027])
def test_unselected_category_d_route_does_not_restrict_reported_years(year):
    """The capability limit belongs to opt-in assessment, not old SP receipts."""
    simulation = Simulation(situation=pension_situation(year, assessed=False))
    assert list(simulation.calculate("category_d_state_pension", year)) == [0, 0]
    assert list(simulation.calculate("state_pension", year)) == [0, 0]


def test_assessed_category_d_accepts_the_projected_2027_model_year():
    """DWP's proposed 2027-28 table gives £115.05 weekly, not enacted law."""
    # Proposed benefit and pension rates 2027 to 2028, State Pension:
    # https://www.gov.uk/government/publications/benefit-and-pension-rates-2027-to-2028/proposed-benefit-and-pension-rates-2027-to-2028#state-pension
    # 52 * £115.05 = £5,982.60. The unselected neighbour stays reported.
    simulation = Simulation(situation=pension_situation(2027, assessed=True))
    assert list(
        simulation.calculate("category_d_state_pension", 2027)
    ) == pytest.approx([5_982.60, 0], abs=0.01)


def mixed_pension_situation():
    data = pension_situation(2026, assessed=True)
    for person in data["people"].values():
        person.update(
            {
                "state_pension_reported": {2026: 5_213},
                "state_pension_flat_share": {2026: 0},
                "state_pension_addon_weekly_base": {2026: 100},
                "state_pension_split_type": {2026: "BASIC"},
            }
        )
    data["people"]["person1"].update(
        {
            "category_d_state_pension_assessed_basic": {2026: 2_600},
            "category_d_state_pension_assessed_additional": {2026: 1_040},
        }
    )
    return data


def test_mixed_category_d_preserves_reported_row_error_index():
    data = mixed_pension_situation()
    for person in data["people"].values():
        person["state_pension_flat_share"] = {2026: 2}
    with pytest.raises(ValueError, match="state_pension_flat_share at row 1 in 2026"):
        simulation = Simulation(situation=data)
        simulation.calculate("state_pension", 2026)


@pytest.mark.parametrize(
    "missing", ["state_pension_flat_share", "state_pension_addon_weekly_base"]
)
def test_mixed_category_d_requires_both_reported_split_inputs(missing):
    data = mixed_pension_situation()
    for person in data["people"].values():
        del person[missing]
    with pytest.raises(ValueError, match=f"{missing} must be supplied for 2026"):
        simulation = Simulation(situation=data)
        simulation.calculate("state_pension", 2026)


@pytest.mark.parametrize(
    "name, value",
    [
        ("state_pension_reported", -1),
        ("state_pension_flat_share", 2),
        ("state_pension_flat_share", None),
        ("state_pension_addon_weekly_base", -100),
        ("state_pension_addon_weekly_base", 99),
        ("state_pension_addon_weekly_base", None),
        ("state_pension_split_type", "NEW"),
        ("state_pension_split_type", None),
    ],
)
def test_the_split_of_an_assessed_person_is_neither_checked_nor_used(name, value):
    """An assessed award replaces the report, so a report or split that would
    raise or warn for a reported pension does neither on an assessed row, and
    the reported neighbour keeps a split that adds up (100 x 52 = 5,200)."""
    data = mixed_pension_situation()
    assessed = data["people"]["person1"]
    if value is None:
        del assessed[name]
    else:
        assessed[name] = {2026: value}
    with warnings.catch_warnings():
        warnings.simplefilter("error", StatePensionSplitIgnoredWarning)
        simulation = Simulation(situation=data)
        assert simulation.calculate("state_pension", 2026).tolist() == [6_812, 5_213]
        assert simulation.calculate("additional_state_pension", 2026).tolist() == [
            1_040,
            5_200,
        ]
        overlapping = simulation.calculate("overlapping_state_pension", 2026).tolist()
        assert overlapping == pytest.approx([5_759, 5_200], abs=0.01)


def test_an_assessed_year_leaves_the_data_year_report_and_split_alone():
    """Both report £160 a week in 2024-25, £159.75 without the age addition,
    all of it additional pension. One is assessed in 2026-27 with £50 a week
    of basic pension: 2,600 + (110.75 - 50) x 52 + 13 = 5,772. The other's
    additional pension rises by 1.7% (SI 2025/295) and 3.8% (SI 2026/148):
    8,307 x 1.017 x 1.038 = 8,769.25."""
    split = {
        "state_pension_flat_share": 0,
        "state_pension_addon_weekly_base": 159.75,
        "state_pension_split_type": "BASIC",
    }
    simulation = Microsimulation(
        dataset=year_dataset(
            [pensioner(82, 160), pensioner(82, 160)], 2024, person_inputs=split
        )
    )
    for name, value in {
        "state_pension_use_assessed_category_d": [True, False],
        "category_d_state_pension_assessed_conditions_met": [True, False],
        "category_d_state_pension_assessed_basic": [2_600, 0],
    }.items():
        simulation.set_input(name, 2026, np.array(value))
    np.testing.assert_allclose(
        calculate(simulation, "state_pension", 2024), [8_320, 8_320], atol=0.01
    )
    # The model's price index is rounded to five decimal places a year.
    np.testing.assert_allclose(
        calculate(simulation, "additional_state_pension", 2026), [0, 8_769.25], atol=0.2
    )
    np.testing.assert_allclose(
        calculate(simulation, "state_pension", 2026), [5_772, 8_782.25], atol=0.2
    )


@pytest.mark.parametrize("change", ["public_delete", "raw_reset"])
def test_mixed_category_d_mode_change_refreshes_the_split(change):
    simulation = Simulation(situation=mixed_pension_situation())
    assert simulation.calculate("state_pension", 2026).tolist() == [6_812, 5_213]
    name = "state_pension_use_assessed_category_d"
    if change == "public_delete":
        simulation.delete_arrays(name, 2026)
    else:
        simulation.get_holder(name).put_in_cache(
            np.array([False, False]), period(2026), simulation.branch_name
        )
        simulation.reset_calculations()
    assert simulation.calculate("state_pension", 2026).tolist() == [5_213, 5_213]
    assert simulation.calculate("additional_state_pension", 2026).tolist() == [
        5_200,
        5_200,
    ]
    for split_name, expected in (
        ("state_pension_flat_share", [0, 0]),
        ("state_pension_addon_weekly_base", [100, 100]),
    ):
        assert (
            supplied_input(simulation.persons, split_name, period(2026)).tolist()
            == expected
        )


@pytest.mark.parametrize(
    "keep", [[True, False], [False, True], [True, True], [True, False, True]]
)
def test_mixed_category_d_warm_subset_matches_the_whole_population(keep):
    data = mixed_pension_situation()
    if len(keep) == 3:
        data["people"]["person3"] = deepcopy(data["people"]["person2"])
        data["benunits"]["benunit3"] = {"members": ["person3"]}
        data["households"]["household3"] = {"members": ["person3"]}
    simulation = Simulation(situation=data)
    simulation.calculate("basic_state_pension", 2026)
    decisions = simulation._state_pension_split_decisions.copy()
    with household_subset(simulation, "category_d_subset", np.array(keep)) as subset:
        if all(keep):
            assert subset.simulation is simulation
        else:
            assert subset.person is not None
        for name in (
            "additional_state_pension",
            "state_pension",
            "overlapping_state_pension",
        ):
            actual = subset.simulation.calculate(name, 2026)
            expected = subset.take(simulation.calculate(name, 2026))
            np.testing.assert_array_equal(actual, expected)
    assert simulation._state_pension_split_decisions == decisions
