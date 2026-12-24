"""A frame's declared data origin survives earlier supplied inputs.

These synthetic records exercise public import/export contracts. The pension
case uses existing current-main inputs and a naturally calculated final award;
the other amounts are supplied-value identities, not statutory rate oracles.
"""

import warnings
from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.input_dataframe import dataset_from_input_dataframe
from policyengine_uk.scenarios import no_economic_assumptions


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2025
DATA_YEAR = "policyengine_uk.data_year"
ISA_CONTRACT = "policyengine_uk.isa_income_contract"
SAVINGS_PROJECTION = "policyengine_uk.savings_income_projection"
LEGACY = {
    "version": 1,
    "representation": "legacy_gross",
    "projection": "legacy_gross",
}
NORMALIZED = {
    "version": 1,
    "representation": "additive",
    "projection": "legacy_gross",
}
ADDITIVE = {
    "version": 1,
    "representation": "additive",
    "projection": "additive",
}


@pytest.fixture(scope="module")
def tax_benefit_system():
    return CountryTaxBenefitSystem()


def observed_dataset():
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [71],
                "state_pension_reported": [9_500.0],
                "state_pension_type": ["BASIC"],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "region": ["LONDON"],
                "council_tax": [0.0],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "rent": [0.0],
            }
        ),
        fiscal_year=YEAR,
    )


def observed():
    return Simulation(dataset=observed_dataset(), scenario=no_economic_assumptions)


def situation():
    return {
        "people": {"person": {"age": {YEAR: 40}}},
        "benunits": {"benunit": {"members": ["person"]}},
        "households": {"household": {"members": ["person"]}},
    }


def frame():
    return pd.DataFrame(
        {
            "person_id__2025": [1],
            "person_benunit_id__2025": [1],
            "person_household_id__2025": [1],
            "age__2025": [71],
            "hours_worked__2024": [1.0],
        }
    )


def load(source):
    return Simulation(dataset=source, scenario=no_economic_assumptions)


def origin(simulation):
    return min(simulation.dataset.years)


def test_earlier_input_round_trips_preserve_natural_final_state_pension():
    original = observed()
    original.set_input("hours_worked", 2024, [1.0])
    assert origin(original) == YEAR
    assert original.calculate("hours_worked", 2024).tolist() == [1.0]
    assert original.calculate("state_pension", YEAR).tolist() == [9_500.0]

    exported = original.to_input_dataframe()
    for _ in range(2):
        restored = load(exported)
        # Earlier facts must survive without turning into the pension data year.
        assert restored.calculate("hours_worked", 2024).tolist() == [1.0]
        assert restored.calculate("state_pension", YEAR).tolist() == [9_500.0]
        assert origin(restored) == YEAR
        assert restored.calculate("person_id", 2024).tolist() == [1]
        exported = restored.to_input_dataframe()
        assert exported.attrs[DATA_YEAR] == YEAR
        assert exported["hours_worked__2024"].tolist() == [1.0]


@pytest.mark.parametrize("include_computed", [False, True])
def test_data_exports_declare_origin_without_changing_supplied_inputs(
    include_computed,
):
    simulation = observed()
    simulation.set_input("hours_worked", 2024, [1.0])
    assert simulation.calculate("state_pension", YEAR).tolist() == [9_500.0]
    supplied_before = set(simulation._user_input_keys)
    exported = simulation.to_input_dataframe(
        include_computed_variables=include_computed
    )

    assert simulation._user_input_keys == supplied_before
    assert exported.attrs[DATA_YEAR] == YEAR
    assert exported["hours_worked__2024"].tolist() == [1.0]
    assert ("state_pension__2025" in exported) is include_computed
    assert load(exported).dataset.years[0] == YEAR


@pytest.mark.parametrize("copy_kind", ["clone", "branch"])
def test_data_copies_keep_their_origin_declaration(copy_kind):
    original = observed()
    original.set_input("hours_worked", 2024, [1.0])
    copied = (
        original.clone() if copy_kind == "clone" else original.get_branch("origin-copy")
    )
    assert copied.to_input_dataframe().attrs[DATA_YEAR] == YEAR
    assert origin(load(copied.to_input_dataframe())) == YEAR
    assert origin(original) == YEAR


def test_a_situation_internal_dataset_is_not_an_observed_origin():
    simulation = Simulation(situation=situation())
    simulation.set_input("hours_worked", 2024, [1.0])
    assert simulation.dataset is not None
    assert DATA_YEAR not in simulation.to_input_dataframe().attrs


def test_a_data_clone_rebuilt_from_a_situation_has_no_origin_declaration():
    original = observed()
    rebuilt = original.clone()
    rebuilt.build_from_situation(situation())
    rebuilt.set_input("hours_worked", 2024, [1.0])

    assert rebuilt.dataset is not None
    assert DATA_YEAR not in rebuilt.to_input_dataframe().attrs
    assert original.to_input_dataframe().attrs[DATA_YEAR] == YEAR


def test_an_unmarked_legacy_frame_still_infers_the_first_data_year():
    source = frame()
    assert DATA_YEAR not in source.attrs
    with pytest.warns(UserWarning, match=AMBIGUOUS_ORIGIN_WARNING):
        simulation = load(source)

    assert origin(simulation) == 2024
    assert simulation.calculate("hours_worked", 2024).tolist() == [1.0]
    assert simulation.calculate("age", YEAR).tolist() == [71]


def test_an_explicit_origin_keeps_earlier_facts_and_caller_metadata():
    source = frame()
    source.attrs[DATA_YEAR] = YEAR
    source.attrs["caller"] = {"nested": ["leave", "alone"]}
    before = source.copy(deep=True)
    attrs_before = deepcopy(source.attrs)

    simulation = load(source)
    exported = simulation.to_input_dataframe()
    assert origin(simulation) == YEAR
    assert simulation.calculate("hours_worked", 2024).tolist() == [1.0]
    assert simulation.calculate("person_id", 2024).tolist() == [1]
    assert exported.attrs[DATA_YEAR] == YEAR
    pd.testing.assert_frame_equal(source, before)
    assert source.attrs == attrs_before


MOVED_ORIGIN_WARNING = "Input DataFrame declares 2025 as its data year"
# The full basic State Pension a week: Social Security Contributions and
# Benefits Act 1992 s.44(4), as amended by SI 2025/295 art 4(2)(b) for 2025-26
# and SI 2026/148 art 4(2)(b) for 2026-27. The model counts 52 weeks a year.
FULL_BASIC_PENSION = {2025: 176.45 * 52, 2026: 184.90 * 52}


def full_basic_pensioner(year):
    data = observed_dataset()
    return UKSingleYearDataset(
        person=data.person.assign(
            age=71 + year - YEAR, state_pension_reported=FULL_BASIC_PENSION[year]
        ),
        benunit=data.benunit,
        household=data.household,
        fiscal_year=year,
    )


def test_a_frame_cut_to_a_later_year_keeps_its_state_pension():
    original = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[full_basic_pensioner(year) for year in FULL_BASIC_PENSION]
        )
    )
    # 184.90 * 52 = 9,614.80 in 2026-27.
    assert original.calculate("state_pension", 2026).tolist() == pytest.approx(
        [9_614.80], abs=0.01
    )
    exported = original.to_input_dataframe()
    assert exported.attrs[DATA_YEAR] == 2025

    cut = exported[[name for name in exported if name.endswith("__2026")]].copy()
    # Whether a selection keeps attrs can vary by pandas version.
    cut.attrs = deepcopy(exported.attrs)
    assert "state_pension_reported__2026" in cut
    with pytest.warns(UserWarning, match=MOVED_ORIGIN_WARNING) as notices:
        restored = Simulation(dataset=cut)

    moved = [
        str(notice.message)
        for notice in notices
        if str(notice.message).startswith(MOVED_ORIGIN_WARNING)
    ]
    assert len(moved) == 1
    assert "taken as 2026" in moved[0]
    # An empty 2025 at the front would read as a report of zero.
    assert restored.dataset.years == [2026]
    assert restored.calculate("state_pension", 2026).tolist() == pytest.approx(
        [9_614.80], abs=0.01
    )
    assert restored.to_input_dataframe().attrs[DATA_YEAR] == 2026
    assert cut.attrs == exported.attrs


def test_a_moved_origin_still_replays_inputs_before_it(tax_benefit_system):
    source = pd.DataFrame(
        {
            "person_id__2025": [1],
            "hours_worked__2024": [4.0],
            "hours_worked__2026": [6.0],
            "hours_worked__2027": [7.0],
        }
    )
    source.attrs[DATA_YEAR] = YEAR
    with pytest.warns(UserWarning, match=MOVED_ORIGIN_WARNING):
        dataset, replayed, _ = dataset_from_input_dataframe(
            source, tax_benefit_system, YEAR
        )

    assert dataset.years == [2026, 2027]
    assert dataset[2026].person.hours_worked.tolist() == [6.0]
    assert [(name, period, values.tolist()) for name, period, values in replayed] == [
        ("hours_worked", "2024", [4.0])
    ]


def test_a_declared_origin_with_only_earlier_inputs_is_kept(tax_benefit_system):
    source = pd.DataFrame({"person_id__2025": [1], "hours_worked__2024": [4.0]})
    source.attrs[DATA_YEAR] = YEAR
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        dataset, _, _ = dataset_from_input_dataframe(source, tax_benefit_system, YEAR)

    assert dataset.years == [YEAR]


def test_an_earlier_input_leaves_later_years_frozen():
    # no_economic_assumptions holds later years at the data year's amount:
    # rent of 6,000 in 2025 stays 6,000 in 2026, whatever 2024 was.
    source = pd.DataFrame(
        {
            "person_id__2025": [1],
            "rent__2024": [5_800.0],
            "rent__2025": [6_000.0],
            "rent__2026": [6_300.0],
        }
    )
    source.attrs[DATA_YEAR] = YEAR
    rents = {2024: 5_800.0, 2025: 6_000.0}

    unfrozen = Simulation(dataset=source)
    for year, rent in {**rents, 2026: 6_300.0}.items():
        assert unfrozen.calculate("rent", year).tolist() == [rent]

    frozen = load(source)
    assert frozen.dataset[2026].household.rent.tolist() == [6_000.0]
    for year, rent in {**rents, 2026: 6_000.0}.items():
        assert frozen.calculate("rent", year).tolist() == [rent]


def test_an_earlier_input_leaves_later_gross_savings_interest_frozen():
    # Gross interest includes the ISA interest, so ordinary interest is
    # 200 - 50 = 150 in 2024 and 700 - 100 = 600 in 2025. The freeze holds the
    # gross 700 and leaves each year's ISA amount: 700 - 110 = 590 in 2026.
    source = pd.DataFrame(
        {
            "person_id__2025": [1],
            "age__2025": [40],
            "savings_interest_income__2024": [200.0],
            "savings_interest_income__2025": [700.0],
            "savings_interest_income__2026": [770.0],
            "individual_savings_account_interest_income__2024": [50.0],
            "individual_savings_account_interest_income__2025": [100.0],
            "individual_savings_account_interest_income__2026": [110.0],
        }
    )
    source.attrs[DATA_YEAR] = YEAR
    source.attrs[ISA_CONTRACT] = {
        "version": 1,
        "years": {str(year): deepcopy(LEGACY) for year in (2024, 2025, 2026)},
    }

    simulation = load(source)
    for year, ordinary in {2024: 150.0, 2025: 600.0, 2026: 590.0}.items():
        assert simulation.calculate("savings_interest_income", year).tolist() == [
            ordinary
        ]


@pytest.mark.parametrize("declared_year", [1, YEAR, 9999])
def test_identifier_only_frames_use_a_valid_declared_anchor(
    declared_year, tax_benefit_system
):
    source = pd.DataFrame(
        {
            "person_id__2023": [30, 10],
            "person_benunit_id__2023": [2, 1],
            "person_household_id__2023": [2, 1],
        }
    )
    source.attrs[DATA_YEAR] = declared_year
    dataset, _, _ = dataset_from_input_dataframe(source, tax_benefit_system, YEAR)

    assert dataset.years == [declared_year]
    assert dataset[declared_year].person.person_id.tolist() == [30, 10]
    assert dataset[declared_year].benunit.benunit_id.tolist() == [1, 2]


def test_an_origin_declaration_cannot_supply_a_missing_population(
    tax_benefit_system,
):
    source = pd.DataFrame()
    source.attrs[DATA_YEAR] = YEAR
    with pytest.raises(ValueError, match="person_id"):
        dataset_from_input_dataframe(source, tax_benefit_system, YEAR)


@pytest.mark.parametrize(
    "invalid",
    [
        True,
        False,
        None,
        "2025",
        2025.0,
        [],
        {},
        0,
        -1,
        10_000,
    ],
    ids=[
        "true",
        "false",
        "none",
        "string",
        "float",
        "list",
        "mapping",
        "zero",
        "negative",
        "too-large",
    ],
)
def test_invalid_explicit_origin_metadata_is_refused(invalid, tax_benefit_system):
    source = frame()
    source.attrs[DATA_YEAR] = invalid
    before = deepcopy(source.attrs)
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        with pytest.raises(ValueError, match=r"(?i)(data.?year|origin)"):
            dataset_from_input_dataframe(source, tax_benefit_system, YEAR)
    assert not ambiguous_origin_notices(notices)
    assert source.attrs == before


def test_declared_origin_preserves_multiple_periods_and_group_row_order():
    source = pd.DataFrame(
        {
            "person_id__2022": [30, 10, 20],
            "person_benunit_id__2022": [2, 1, 2],
            "person_household_id__2022": [2, 1, 2],
            "hours_worked__2023": [3.0, 1.0, 2.0],
            "benunit_reported_capital__2023": [200.0, 100.0, 200.0],
            "age__2025": [71, 72, 73],
            "council_tax__2025": [2_000.0, 1_000.0, 2_000.0],
            "hours_worked__2027": [6.0, 4.0, 5.0],
        }
    )
    source.attrs[DATA_YEAR] = YEAR

    for _ in range(2):
        simulation = load(source)
        assert origin(simulation) == YEAR
        assert 2023 not in simulation.dataset.years
        assert 2027 in simulation.dataset.years
        assert simulation.calculate("person_id", 2023).tolist() == [30, 10, 20]
        assert simulation.calculate("benunit_id", 2023).tolist() == [1, 2]
        assert simulation.calculate("household_id", 2023).tolist() == [1, 2]
        assert simulation.calculate("hours_worked", 2023).tolist() == [3, 1, 2]
        assert simulation.calculate("benunit_reported_capital", 2023).tolist() == [
            100,
            200,
        ]
        assert simulation.calculate("council_tax", YEAR).tolist() == [1_000, 2_000]
        assert simulation.calculate("hours_worked", 2027).tolist() == [6, 4, 5]
        source = simulation.to_input_dataframe()
        assert source["person_id__2023"].tolist() == [30, 10, 20]
        assert source["person_id__2027"].tolist() == [30, 10, 20]


@pytest.mark.parametrize(
    "first, february",
    [("month", 1_000 / 11), ("year", 100.0)],
)
def test_earlier_month_and_year_replay_preserves_order_and_later_years(first, february):
    entries = [
        ("ni_class_1_employee__2024-01", [200.0]),
        ("ni_class_1_employee__2024", [1_200.0]),
    ]
    if first == "year":
        entries.reverse()
    source = pd.DataFrame(
        {
            "person_id__2025": [1],
            "age__2025": [40],
            "ni_class_1_employee__2023": [600.0],
            **dict(entries),
            "ni_class_1_employee__2025": [3_600.0],
            "ni_class_1_employee__2026": [2_400.0],
        }
    )
    source.attrs[DATA_YEAR] = YEAR

    for _ in range(2):
        simulation = load(source)
        assert origin(simulation) == YEAR
        assert simulation.calculate("ni_class_1_employee", "2024-01").tolist() == [
            200.0
        ]
        for month in ("2024-02", "2024-12"):
            assert simulation.calculate(
                "ni_class_1_employee", month
            ).tolist() == pytest.approx([february], abs=0.0001)
        for month, expected in [
            ("2023-02", 50.0),
            ("2025-02", 300.0),
            ("2026-02", 200.0),
        ]:
            assert simulation.calculate("ni_class_1_employee", month).tolist() == [
                expected
            ]
        source = simulation.to_input_dataframe()


def test_earlier_isa_year_retains_normalization_and_projection_on_two_reloads():
    source = pd.DataFrame(
        {
            "person_id__2025": [2, 1],
            "person_benunit_id__2025": [2, 1],
            "person_household_id__2025": [2, 1],
            "age__2025": [40, 41],
            # Legacy gross minus explicit ISA produces signed ordinary interest.
            "savings_interest_income__2024": [200.0, -200.0],
            "individual_savings_account_interest_income__2024": [500.0, 50.0],
            # The origin year instead declares already-additive amounts.
            "savings_interest_income__2025": [700.0, -20.0],
            "individual_savings_account_interest_income__2025": [100.0, 40.0],
        }
    )
    source.attrs[DATA_YEAR] = YEAR
    source.attrs[ISA_CONTRACT] = {
        "version": 1,
        "years": {"2024": deepcopy(LEGACY), "2025": deepcopy(ADDITIVE)},
    }
    source.attrs[SAVINGS_PROJECTION] = "obr_savings_income_2022_2025"
    caller_values = source.copy(deep=True)
    caller_attrs = deepcopy(source.attrs)

    simulation = load(source)
    for cycle in range(3):
        assert origin(simulation) == YEAR
        assert 2024 not in simulation.dataset.years
        np.testing.assert_array_equal(
            simulation.calculate("savings_interest_income", 2024),
            [-300.0, -250.0],
        )
        np.testing.assert_array_equal(
            simulation.calculate("individual_savings_account_interest_income", 2024),
            [500.0, 50.0],
        )
        np.testing.assert_array_equal(
            simulation.calculate("savings_interest_income", YEAR), [700.0, -20.0]
        )
        exported = simulation.to_input_dataframe()
        assert exported.attrs[DATA_YEAR] == YEAR
        assert exported.attrs[SAVINGS_PROJECTION] == ("obr_savings_income_2022_2025")
        assert exported.attrs[ISA_CONTRACT]["years"]["2024"] == NORMALIZED
        assert exported.attrs[ISA_CONTRACT]["years"]["2025"] == ADDITIVE
        assert exported["savings_interest_income__2024"].tolist() == [-300.0, -250.0]
        if cycle < 2:
            simulation = load(exported)

    pd.testing.assert_frame_equal(source, caller_values)
    assert source.attrs == caller_attrs


@pytest.mark.parametrize("missing_year", ["2024", "2025"])
def test_declared_origin_does_not_relax_isa_envelope_coverage(
    missing_year, tax_benefit_system
):
    source = frame()
    source["savings_interest_income__2024"] = [200.0]
    source["individual_savings_account_interest_income__2024"] = [50.0]
    source.attrs[DATA_YEAR] = YEAR
    contracts = {"2024": deepcopy(LEGACY), "2025": deepcopy(ADDITIVE)}
    del contracts[missing_year]
    source.attrs[ISA_CONTRACT] = {"version": 1, "years": contracts}
    with pytest.raises(ValueError, match="ISA income contract"):
        dataset_from_input_dataframe(source, tax_benefit_system, YEAR)


def test_earlier_isa_only_year_still_normalizes_later_legacy_gross():
    source = pd.DataFrame(
        {
            "person_id__2025": [2, 1],
            "person_benunit_id__2025": [2, 1],
            "person_household_id__2025": [2, 1],
            "individual_savings_account_interest_income__2024": [500.0, 50.0],
            "age__2025": [40, 41],
            "savings_interest_income__2025": [200.0, 500.0],
            "other_investment_income__2025": [400.0, 100.0],
        }
    )
    source.attrs[ISA_CONTRACT] = {
        "version": 1,
        "years": {"2024": deepcopy(ADDITIVE), "2025": deepcopy(LEGACY)},
    }
    source.attrs[SAVINGS_PROJECTION] = "obr_savings_income_2022_2025"
    assert "savings_interest_income__2024" not in source
    assert "individual_savings_account_interest_income__2025" not in source

    # Existing unmarked import carries the earlier explicit ISA exemption
    # when normalizing the later gross amount: [200-500, 500-50].
    with pytest.warns(UserWarning, match=AMBIGUOUS_ORIGIN_WARNING):
        reference = load(source)
    ordinary = reference.calculate("savings_interest_income", YEAR)
    taxable = reference.calculate("taxable_savings_interest_income", YEAR)
    np.testing.assert_array_equal(ordinary, [-300.0, 450.0])
    # Taxable savings are max(0, signed ordinary + other investment income).
    np.testing.assert_array_equal(taxable, [100.0, 550.0])

    declared = source.copy(deep=True)
    declared.attrs = deepcopy(source.attrs)
    declared.attrs[DATA_YEAR] = YEAR
    before = declared.copy(deep=True)
    attrs_before = deepcopy(declared.attrs)
    simulation = load(declared)

    for cycle in range(3):
        np.testing.assert_array_equal(
            simulation.calculate("savings_interest_income", YEAR),
            [-300.0, 450.0],
        )
        np.testing.assert_array_equal(
            simulation.calculate("taxable_savings_interest_income", YEAR),
            [100.0, 550.0],
        )
        np.testing.assert_array_equal(
            simulation.calculate("savings_interest_income", YEAR), ordinary
        )
        np.testing.assert_array_equal(
            simulation.calculate("individual_savings_account_interest_income", 2024),
            [500.0, 50.0],
        )
        assert origin(simulation) == YEAR
        assert 2024 not in simulation.dataset.years
        exported = simulation.to_input_dataframe()
        assert exported.attrs[DATA_YEAR] == YEAR
        assert exported.attrs[ISA_CONTRACT]["years"]["2024"] == ADDITIVE
        assert exported.attrs[ISA_CONTRACT]["years"]["2025"] == NORMALIZED
        assert exported.attrs[SAVINGS_PROJECTION] == ("obr_savings_income_2022_2025")
        if cycle < 2:
            simulation = load(exported)

    pd.testing.assert_frame_equal(declared, before)
    assert declared.attrs == attrs_before


AMBIGUOUS_ORIGIN_WARNING = "Unmarked input DataFrame has ambiguous data-year provenance"


def ambiguous_origin_notices(notices):
    return [
        notice
        for notice in notices
        if issubclass(notice.category, UserWarning)
        and str(notice.message).startswith(AMBIGUOUS_ORIGIN_WARNING)
    ]


def test_attrs_loss_warns_without_claiming_recovered_origin():
    original = observed()
    original.set_input("hours_worked", 2024, [1.0])
    assert original.calculate("state_pension", YEAR).tolist() == [9_500.0]
    exported = original.to_input_dataframe()
    caller_values = exported.copy(deep=True)
    caller_attrs = deepcopy(exported.attrs)

    with warnings.catch_warnings(record=True) as marked_notices:
        warnings.simplefilter("always")
        marked = load(exported)
    assert not ambiguous_origin_notices(marked_notices)
    assert origin(marked) == YEAR
    assert marked.calculate("state_pension", YEAR).tolist() == [9_500.0]

    # Remove only this declaration deterministically: pandas transform
    # propagation varies by version, and ISA/projection metadata still applies.
    lost = exported.copy(deep=True)
    lost.attrs = deepcopy(exported.attrs)
    del lost.attrs[DATA_YEAR]
    lost_values = lost.copy(deep=True)
    lost_attrs = deepcopy(lost.attrs)
    with pytest.warns(UserWarning, match=AMBIGUOUS_ORIGIN_WARNING) as notices:
        restored = Simulation(dataset=lost)

    target = ambiguous_origin_notices(notices)
    assert len(target) == 1
    message = str(target[0].message)
    assert "2024" in message and str(max(original.dataset.years)) in message
    assert DATA_YEAR in message
    # A notice exposes the legacy choice; it cannot recover the lost origin.
    assert origin(restored) == 2024
    assert restored.calculate("hours_worked", 2024).tolist() == [1.0]
    assert restored.calculate("state_pension_reported", YEAR).tolist() == [9_500.0]
    pd.testing.assert_frame_equal(exported, caller_values)
    assert exported.attrs == caller_attrs
    pd.testing.assert_frame_equal(lost, lost_values)
    assert lost.attrs == lost_attrs


@pytest.mark.parametrize("include_middle", [False, True], ids=["reverse", "middle"])
def test_unmarked_recognized_whole_year_span_warns_once(
    include_middle, tax_benefit_system
):
    entries = [
        ("hours_worked__2026", [6.0]),
        ("hours_worked__2024", [4.0]),
    ]
    if include_middle:
        entries.insert(1, ("hours_worked__2025", [5.0]))
    source = pd.DataFrame({"person_id__2025": [1], **dict(entries)})
    source.attrs["caller"] = {"nested": ["leave", "alone"]}
    caller_values = source.copy(deep=True)
    caller_attrs = deepcopy(source.attrs)

    with pytest.warns(UserWarning, match=AMBIGUOUS_ORIGIN_WARNING) as notices:
        dataset, _, _ = dataset_from_input_dataframe(source, tax_benefit_system, YEAR)

    target = ambiguous_origin_notices(notices)
    assert len(target) == 1
    message = str(target[0].message)
    assert "2024" in message and "2026" in message
    assert DATA_YEAR in message
    assert dataset.years == ([2024, 2025, 2026] if include_middle else [2024, 2026])
    assert dataset[2024].person.hours_worked.tolist() == [4.0]
    assert dataset[2026].person.hours_worked.tolist() == [6.0]
    if include_middle:
        assert dataset[2025].person.hours_worked.tolist() == [5.0]
    pd.testing.assert_frame_equal(source, caller_values)
    assert source.attrs == caller_attrs


@pytest.mark.parametrize(
    "shape",
    [
        "marked",
        "single-year",
        "month-only",
        "identifier-only",
        "unknown-earlier-year",
        "identifier-later-year",
        "single-year-with-earlier-month",
    ],
)
def test_no_ambiguity_notice_for_marked_or_unambiguous_frames(
    shape, tax_benefit_system
):
    source = pd.DataFrame({"person_id__2025": [1], "age__2025": [71]})
    expected_years = [2025]
    if shape == "marked":
        source["hours_worked__2024"] = [1.0]
        source.attrs[DATA_YEAR] = YEAR
    elif shape == "month-only":
        source = pd.DataFrame(
            {
                "person_id__2025": [1],
                "hours_worked__2024-01": [4.0],
                "hours_worked__2026-01": [6.0],
            }
        )
    elif shape == "identifier-only":
        source = pd.DataFrame({"person_id__2023": [1], "person_id__2026": [1]})
        expected_years = [2023, 2026]
    elif shape == "unknown-earlier-year":
        source["not_a_model_variable__2023"] = [9.0]
    elif shape == "identifier-later-year":
        source["person_id__2030"] = [1]
    elif shape == "single-year-with-earlier-month":
        source["hours_worked__2024-01"] = [4.0]
    source.attrs["caller"] = {"nested": ["leave", "alone"]}
    caller_values = source.copy(deep=True)
    caller_attrs = deepcopy(source.attrs)

    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        dataset, replayed, _ = dataset_from_input_dataframe(
            source, tax_benefit_system, YEAR
        )

    assert not ambiguous_origin_notices(notices)
    assert dataset.years == expected_years
    for year in expected_years:
        assert dataset[year].person.person_id.tolist() == [1]
    if shape == "month-only":
        assert [
            (name, time_period, values.tolist())
            for name, time_period, values in replayed
        ] == [
            ("hours_worked", "2024-01", [4.0]),
            ("hours_worked", "2026-01", [6.0]),
        ]
    elif shape == "marked":
        assert [
            (name, time_period, values.tolist())
            for name, time_period, values in replayed
        ] == [("hours_worked", "2024", [1.0])]
    pd.testing.assert_frame_equal(source, caller_values)
    assert source.attrs == caller_attrs


@pytest.mark.parametrize("invalid", ["isa-coverage", "group-values", "period"])
def test_validation_error_precedes_ambiguity_notice(invalid, tax_benefit_system):
    source = frame()
    if invalid == "isa-coverage":
        source["savings_interest_income__2024"] = [200.0]
        source["individual_savings_account_interest_income__2024"] = [50.0]
        source.attrs[ISA_CONTRACT] = {
            "version": 1,
            "years": {"2025": deepcopy(ADDITIVE)},
        }
    elif invalid == "group-values":
        source = pd.DataFrame(
            {
                "person_id__2025": [1, 2],
                "person_benunit_id__2025": [1, 1],
                "person_household_id__2025": [1, 1],
                "age__2025": [71, 72],
                "hours_worked__2024": [1.0, 2.0],
                "council_tax__2025": [1_000.0, 2_000.0],
            }
        )
    else:
        source["hours_worked__not-a-period"] = [1.0]
    source.attrs["caller"] = {"nested": ["leave", "alone"]}
    caller_values = source.copy(deep=True)
    caller_attrs = deepcopy(source.attrs)

    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        with pytest.raises(ValueError):
            dataset_from_input_dataframe(source, tax_benefit_system, YEAR)

    assert not ambiguous_origin_notices(notices)
    pd.testing.assert_frame_equal(source, caller_values)
    assert source.attrs == caller_attrs
