"""Uprating preserves each year's own inputs and drops inherited copies."""

import h5py
import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation, parameters
from policyengine_uk.data import (
    UKMultiYearDataset,
    UKSingleYearDataset,
    economic_assumptions,
)
from policyengine_uk.data.economic_assumptions import (
    ASSESSED_AWARD_FACTS,
    ASSESSED_AWARD_YEAR_INPUTS,
    YEAR_SPECIFIC_INPUTS,
    apply_uprating,
    extend_single_year_dataset,
)
from policyengine_uk.data.entity_contract import UKDatasetContractError
from policyengine_uk.scenarios import no_economic_assumptions
from policyengine_uk.system import system


def _table(dataset, name):
    return getattr(dataset, system.variables[name].entity.key)


def _observation(year, name, value=None):
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [45],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["LONDON"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "rent": [0.0],
                "council_tax": [0.0],
            }
        ),
        fiscal_year=year,
    )
    if value is not None:
        _table(dataset, name)[name] = value
    return dataset


@pytest.mark.parametrize("name", sorted(YEAR_SPECIFIC_INPUTS))
@pytest.mark.parametrize("reset", [False, True], ids=["direct", "after-reset"])
@pytest.mark.parametrize("later_value", [7_000.0, None], ids=["stored", "absent"])
def test_uprating_preserves_each_years_input(name, reset, later_value):
    dataset = UKMultiYearDataset(
        datasets=[
            _observation(2025, name, 2_000.0),
            _observation(2026, name, later_value),
        ]
    )
    if reset:
        dataset.reset_uprating()

    result = apply_uprating(dataset, parameters)

    assert _table(result[2025], name)[name].tolist() == [2_000.0]
    later = _table(result[2026], name)
    if later_value is None:
        assert name not in later
    else:
        assert name in later
        assert later[name].tolist() == [later_value]


def _uprated_value_in_2031(name):
    # 2031 is the first year that also applies unmapped indices.
    previous = _observation(2030, name, 2_000.0)
    current = _observation(2031, name, 7_000.0)
    result = economic_assumptions.apply_single_year_uprating(
        current, previous, parameters
    )
    return _table(result, name)[name].item()


def test_mapped_growth_preserves_stored_unused_allowance(monkeypatch):
    name = "unused_pension_annual_allowance"
    mapping = economic_assumptions._uprating_index_map()
    earnings = "gov.economic_assumptions.yoy_growth.obr.average_earnings"
    monkeypatch.setattr(
        economic_assumptions,
        "_uprating_index_map",
        lambda: {**mapping, earnings: [*mapping[earnings], name]},
    )

    assert _uprated_value_in_2031(name) == 7_000.0


def test_unmapped_growth_preserves_stored_unused_allowance(monkeypatch):
    name = "unused_pension_annual_allowance"
    monkeypatch.setattr(
        economic_assumptions,
        "_unmapped_uprating_indices",
        lambda uprating: {name: economic_assumptions.RESIDENTIAL_PROPERTY_INDEX},
    )

    assert _uprated_value_in_2031(name) == 7_000.0


@pytest.mark.parametrize("name", sorted(YEAR_SPECIFIC_INPUTS))
def test_extension_keeps_input_only_in_the_first_year(name):
    source = _observation(2025, name, 2_000.0)
    result = extend_single_year_dataset(source, parameters, end_year=2027)

    assert _table(source, name)[name].tolist() == [2_000.0]
    assert _table(result[2025], name)[name].tolist() == [2_000.0]
    for year in (2026, 2027):
        assert name not in _table(result[year], name)


def test_chargeable_amount_uses_each_years_unused_allowance_after_reset_and_uprating():
    name = "unused_pension_annual_allowance"
    dataset = UKMultiYearDataset(
        datasets=[_observation(2025, name, 2_000.0), _observation(2026, name, 7_000.0)]
    )
    for year in dataset.years:
        dataset[year].person["pension_contributions_for_annual_allowance"] = 70_000.0
        dataset[year].person["pension_annual_allowance"] = 60_000.0

    dataset.reset_uprating()
    simulation = Simulation(dataset=apply_uprating(dataset, parameters))

    # Each year's unused allowance reduces the £10,000 excess pound for pound.
    chargeable = "pension_annual_allowance_chargeable_amount"
    assert simulation.calculate(chargeable, 2025).tolist() == [8_000.0]
    assert simulation.calculate(chargeable, 2026).tolist() == [3_000.0]


JSA_WEEKS = "jsa_contrib_assessed_payable_weeks"
JSA_FACTS = {
    "jsa_contrib_use_assessed_award": True,
    "jsa_contrib_assessed_conditions_met": True,
    "would_claim_jsa_contrib": True,
}


def _with_person_facts(dataset, facts):
    for name, value in facts.items():
        dataset.person[name] = value
    return dataset


def test_a_projected_dataset_pays_assessed_jsa_weeks_once():
    # Jobseekers Act 1995 s. 5(1): 182 days for one pair of contribution years.
    # 2026-27: £95.55 x 26 = £2,484.30, which is all 182 days.
    source = _with_person_facts(_observation(2026, JSA_WEEKS, 26), JSA_FACTS)
    simulation = Simulation(
        dataset=extend_single_year_dataset(source, parameters, end_year=2028)
    )

    assert simulation.calculate("jsa_contrib", 2026).item() == pytest.approx(
        2_484.30, abs=0.01
    )
    for year in (2027, 2028):
        # The other facts carry forward, so the week count alone stops it.
        assert simulation.calculate("jsa_contrib_use_assessed_award", year).item()
        assert simulation.calculate("jsa_contrib", year).item() == 0


def test_resetting_uprating_keeps_each_years_own_jsa_weeks():
    # 2025-26: £92.05 x 16 = £1,472.80. 2026-27: £95.55 x 10 = £955.50.
    dataset = UKMultiYearDataset(
        datasets=[
            _with_person_facts(_observation(2025, JSA_WEEKS, 16), JSA_FACTS),
            _with_person_facts(_observation(2026, JSA_WEEKS, 10), JSA_FACTS),
            _with_person_facts(_observation(2027, JSA_WEEKS), JSA_FACTS),
        ]
    )
    dataset.reset_uprating()
    simulation = Simulation(dataset=apply_uprating(dataset, parameters))

    for year, award in ((2025, 1_472.80), (2026, 955.50), (2027, 0)):
        assert simulation.calculate("jsa_contrib", year).item() == pytest.approx(
            award, abs=0.01
        )


def test_a_projected_dataset_keeps_main_bereavement_projection():
    # SI 2017/410 reg. 3: four higher-rate instalments of £350 are £1,400.
    source = _with_person_facts(
        _observation(2026, "bsp_higher_instalments", 4),
        {
            "bsp_add_calculated_award": True,
            "bsp_standard_instalments": 0,
            "bsp_instalments_received_before_year": 0,
        },
    )
    simulation = Simulation(
        dataset=extend_single_year_dataset(source, parameters, end_year=2027)
    )

    assert simulation.calculate("bsp_calculated", 2026).item() == 1_400
    assert simulation.calculate("bsp_add_calculated_award", 2027).item()
    assert simulation.calculate("bsp_calculated", 2027).item() == 1_400


@pytest.mark.parametrize(
    "later_facts, jsa",
    [
        # 2026-27: £95.55 x 10. The first year's facts carry forward.
        ({}, 955.50),
        # (£95.55 - (£20 - £5)) x 10 (SI 2013/378 reg. 59 and Sch. para. 5).
        ({"jsa_contrib_assessed_weekly_net_earnings": 20.0}, 805.50),
        # £101 - £5 = £96 is over £95.55, so nothing is payable.
        ({"jsa_contrib_assessed_weekly_net_earnings": 101.0}, 0),
        ({"jsa_contrib_assessed_conditions_met": False}, 0),
        ({"would_claim_jsa_contrib": False}, 0),
    ],
)
def test_resetting_uprating_keeps_the_facts_with_each_years_jsa_weeks(later_facts, jsa):
    earlier = {**JSA_FACTS, "jsa_contrib_assessed_weekly_net_earnings": 0.0}
    dataset = UKMultiYearDataset(
        datasets=[
            _with_person_facts(_observation(2025, JSA_WEEKS, 0), earlier),
            _with_person_facts(_observation(2026, JSA_WEEKS, 10), later_facts),
        ]
    )
    dataset.reset_uprating()
    simulation = Simulation(dataset=apply_uprating(dataset, parameters))

    assert simulation.calculate("jsa_contrib", 2026).item() == pytest.approx(
        jsa, abs=0.01
    )


def test_resetting_uprating_keeps_a_later_years_assessed_award_switches():
    # Only the JSA switch changes on reset. BSP retains the base award.
    counts = {
        "bsp_higher_instalments": 4,
        "bsp_standard_instalments": 0,
        "bsp_instalments_received_before_year": 0,
        "jsa_contrib_reported": 600.0,
    }
    switches = ("jsa_contrib_use_assessed_award", "bsp_add_calculated_award")
    dataset = UKMultiYearDataset(
        datasets=[
            _with_person_facts(
                _observation(year, JSA_WEEKS, 10),
                {**JSA_FACTS, **counts, **dict.fromkeys(switches, year == 2025)},
            )
            for year in (2025, 2026)
        ]
    )
    dataset.reset_uprating()
    simulation = Simulation(dataset=apply_uprating(dataset, parameters))

    # 2025-26: £92.05 x 10, and four instalments of £350.
    assert simulation.calculate("jsa_contrib", 2025).item() == pytest.approx(
        920.50, abs=0.01
    )
    assert simulation.calculate("bsp_calculated", 2025).item() == 1_400
    # The explicit £600 report takes precedence over CPI projection.
    assert simulation.calculate("jsa_contrib", 2026).item() == pytest.approx(
        600.0, abs=0.01
    )
    assert simulation.calculate("bsp_calculated", 2026).item() == 1_400


def test_no_assessed_award_fact_is_uprated():
    # reset_uprating undoes uprating, so a fact that it keeps must have none.
    mapped = {
        name
        for names in economic_assumptions._uprating_index_map().values()
        for name in names
    }
    kept = ASSESSED_AWARD_FACTS | ASSESSED_AWARD_YEAR_INPUTS
    assert not mapped & kept
    for name in kept:
        assert system.variables[name].uprating is None


def test_resetting_uprating_leaves_an_absent_fact_to_the_latest_earlier_value():
    # The person earns £200 a week from 2026, so 2027's ten weeks pay nothing.
    # 2025's £0 must not come back.
    earnings = "jsa_contrib_assessed_weekly_net_earnings"
    dataset = UKMultiYearDataset(
        datasets=[
            _with_person_facts(
                _observation(2025, JSA_WEEKS, 0), {**JSA_FACTS, earnings: 0.0}
            ),
            _with_person_facts(_observation(2026, JSA_WEEKS), {earnings: 200.0}),
            _observation(2027, JSA_WEEKS, 10),
        ]
    )
    for _ in range(2):
        dataset.reset_uprating()
        dataset = apply_uprating(dataset, parameters)
        assert earnings not in dataset[2027].person
        simulation = Simulation(dataset=dataset)
        assert simulation.calculate(earnings, 2027).item() == 200
        assert simulation.calculate("jsa_contrib", 2027).item() == 0


def _someone_else(dataset):
    dataset.person["person_id"] = 2
    return dataset


@pytest.mark.parametrize(
    "facts",
    [
        {"jsa_contrib_use_assessed_award": False},
        {"jsa_contrib_use_assessed_award": False, JSA_WEEKS: 0},
        {"jsa_contrib_assessed_age": 24.0},
        {"jsa_contrib_assessed_weekly_net_earnings": 20.0},
        {
            "bsp_add_calculated_award": False,
            "bsp_higher_instalments": 0,
            # The default, for "not known".
            "bsp_instalments_received_before_year": -1,
        },
    ],
    ids=["switch", "zero weeks", "age", "earnings", "zero instalments"],
)
def test_resetting_uprating_drops_another_persons_facts(facts):
    dataset = UKMultiYearDataset(
        datasets=[
            _with_person_facts(_observation(2025, JSA_WEEKS, 10), JSA_FACTS),
            _someone_else(_with_person_facts(_observation(2026, JSA_WEEKS), facts)),
        ]
    )
    dataset.reset_uprating()

    # As every record does, 2026 now describes the first year's person.
    assert dataset[2026].person["person_id"].tolist() == [1]
    assert not set(facts) & set(dataset[2026].person.columns)
    simulation = Simulation(dataset=dataset)
    assert simulation.calculate("jsa_contrib_use_assessed_award", 2026).item()
    assert simulation.calculate("jsa_contrib", 2026).item() == 0


def test_resetting_uprating_refuses_another_persons_weeks():
    dataset = UKMultiYearDataset(
        datasets=[
            _observation(2025, JSA_WEEKS, 10),
            _someone_else(_observation(2026, JSA_WEEKS, 10)),
        ]
    )
    with pytest.raises(UKDatasetContractError):
        dataset.reset_uprating()


def _core_file(path, first, later):
    """A Core H5 file with ``first``'s records and later years' columns."""
    with h5py.File(path, "w") as file:
        for name, values in first.load().items():
            if values.dtype.kind in "OU":
                possible_values = system.variables[name].possible_values
                values = possible_values.encode(np.asarray(values))
            file.create_dataset(f"{name}/{first.time_period}", data=values)
        for (name, year), values in later.items():
            file.create_dataset(f"{name}/{year}", data=values)
    return path


@pytest.mark.parametrize(
    "first, second, awards",
    [
        # 2025-26: £92.05 a week. 2026-27: £95.55 a week.
        (26, 26, (2_393.30, 2_484.30)),
        (16, 10, (1_472.80, 955.50)),
        (0, 10, (0, 955.50)),
        (26, 0, (2_393.30, 0)),
        (26, None, (2_393.30, 0)),
        (None, 10, (0, 955.50)),
    ],
)
def test_a_core_file_keeps_each_years_jsa_weeks(tmp_path, first, second, awards):
    base = _with_person_facts(_observation(2025, JSA_WEEKS, first), JSA_FACTS)
    later = {} if second is None else {(JSA_WEEKS, 2026): [second]}
    simulation = Simulation(dataset=_core_file(tmp_path / "jsa.h5", base, later))

    for year, award in zip((2025, 2026, 2027), (*awards, 0)):
        assert simulation.calculate("jsa_contrib", year).item() == pytest.approx(
            award, abs=0.01
        )
    for year, weeks in ((2025, first), (2026, second), (2027, None)):
        stored = simulation.dataset[year].person.get(JSA_WEEKS)
        assert (None if stored is None else stored.tolist()) == (
            None if weeks is None else [weeks]
        )


def _two_people(**facts):
    ids = [1, 2]
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": 45,
                **JSA_FACTS,
                **facts,
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                "region": "LONDON",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
        fiscal_year=2025,
    )


def test_a_core_file_keeps_later_award_facts_with_their_people(tmp_path):
    earnings = "jsa_contrib_assessed_weekly_net_earnings"
    base = _two_people(bsp_add_calculated_award=True)
    rates = system.variables["bsp_initial_payment_rate"].possible_values
    later = {
        # Person 2 comes first in 2026.
        ("person_id", 2026): [2, 1],
        (JSA_WEEKS, 2026): [10, 10],
        (earnings, 2026): [200.0, 20.0],
        ("bsp_higher_instalments", 2026): [2, 0],
        ("bsp_standard_instalments", 2026): [0, 3],
        ("bsp_instalments_received_before_year", 2026): [0, 0],
        ("bsp_initial_payment_year", 2026): [2026, 0],
        ("bsp_initial_payment_rate", 2026): rates.encode(
            np.array(["HIGHER", "UNKNOWN"])
        ),
        # 2027 gives weeks alone, in the first year's order, and 2040 is after
        # the last projected year.
        (JSA_WEEKS, 2027): [0, 10],
        (JSA_WEEKS, 2040): [0, 10],
    }
    simulation = Simulation(dataset=_core_file(tmp_path / "facts.h5", base, later))

    assert simulation.calculate("jsa_contrib", 2025).tolist() == [0, 0]
    # Person 1: (£95.55 - (£20 - £5)) x 10. Person 2's £200 leaves nothing, and
    # still does in later years.
    assert simulation.calculate("jsa_contrib", 2026).tolist() == pytest.approx(
        [805.50, 0], abs=0.01
    )
    for year in (2027, 2040):
        assert simulation.calculate(earnings, year).tolist() == [20, 200]
        assert simulation.calculate(JSA_WEEKS, year).tolist() == [0, 10]
        assert simulation.calculate("jsa_contrib", year).tolist() == [0, 0]
    # As on main, later BSP inputs are discarded.
    assert simulation.calculate("bsp_calculated", 2026).tolist() == [0, 0]
    assert simulation.calculate("bsp_calculated", 2027).tolist() == [0, 0]


def test_a_core_file_keeps_the_facts_of_someone_missing_for_a_year(tmp_path):
    base = _two_people(**{JSA_WEEKS: [16, 0]})
    later = {
        # Person 3 replaces person 1 in 2026. Person 1 is back in 2027.
        ("person_id", 2026): [3, 2],
        ("jsa_contrib_use_assessed_award", 2026): [False, True],
        ("jsa_contrib_assessed_weekly_net_earnings", 2026): [50.0, 20.0],
        (JSA_WEEKS, 2026): [5, 10],
        ("person_id", 2027): [1, 2],
        (JSA_WEEKS, 2027): [10, 0],
    }
    simulation = Simulation(dataset=_core_file(tmp_path / "gap.h5", base, later))

    # Person 1 has 2025's facts throughout: £92.05 x 16, no weeks in 2026, then
    # ten weeks at the 2027 rate. Person 2: (£95.55 - (£20 - £5)) x 10 in 2026.
    rate = system.parameters("2027-04-06").gov.dwp.JSA.contrib.amount_over_25
    for year, awards in (
        (2025, [1_472.80, 0]),
        (2026, [0, 805.50]),
        (2027, [round(rate, 2) * 10, 0]),
    ):
        assert simulation.calculate("jsa_contrib", year).tolist() == pytest.approx(
            awards, abs=0.01
        )


def test_a_core_file_keeps_the_report_of_someone_missing_for_a_year(tmp_path):
    base = _two_people(
        jsa_contrib_use_assessed_award=False, jsa_contrib_reported=[600.0, 955.5]
    )
    later = {
        # Person 3 replaces person 1 in 2026.
        ("person_id", 2026): [3, 2],
        ("jsa_contrib_reported", 2026): [50.0, 123.0],
    }
    simulation = Simulation(dataset=_core_file(tmp_path / "gap.h5", base, later))

    # CPI takes person 1's 600 to 618.66 and 639.82, as with no later reports.
    for year, awards in (
        (2025, [600.0, 955.5]),
        (2026, [618.66, 123.0]),
        (2027, [639.82, 127.21]),
    ):
        assert simulation.calculate("jsa_contrib", year).tolist() == pytest.approx(
            awards, abs=0.01
        )


@pytest.mark.parametrize("saved", [False, True], ids=["memory", "file"])
@pytest.mark.parametrize(
    "weeks, awards",
    [
        # 2025-26: £92.05 a week. 2026-27: £95.55 a week.
        ((26, None), (2_393.30, 0, 0)),
        ((16, 10), (1_472.80, 955.50, 0)),
        ((None, 26), (0, 2_484.30, 0)),
    ],
)
def test_an_exported_year_pays_what_its_simulation_pays(tmp_path, saved, weeks, awards):
    source = Simulation(
        dataset=UKMultiYearDataset(
            datasets=[
                _with_person_facts(_observation(year, JSA_WEEKS, count), JSA_FACTS)
                for year, count in zip((2025, 2026, 2027), (*weeks, None))
            ]
        )
    )
    for year, award in zip((2025, 2026, 2027), awards):
        exported = UKSingleYearDataset.from_simulation(source, year)
        if saved:
            exported.save(str(tmp_path / f"{year}.h5"))
            exported = UKSingleYearDataset(str(tmp_path / f"{year}.h5"))
        reloaded = Simulation(dataset=exported)
        # The export holds that year's own weeks, so the year after pays none.
        for simulation in (source, reloaded):
            assert simulation.calculate("jsa_contrib", year).item() == pytest.approx(
                award, abs=0.01
            )
        assert reloaded.calculate("jsa_contrib", year + 1).item() == 0


def test_an_exported_year_holds_the_projected_report():
    # CPI takes 600 to 639.82 in two years. The projected dataset itself holds
    # no report for 2027, so that a reset can tell a supplied one from it.
    reported = {"jsa_contrib_use_assessed_award": False, "jsa_contrib_reported": 600.0}
    source = Simulation(
        dataset=_with_person_facts(_observation(2025, JSA_WEEKS), reported)
    )
    assert "jsa_contrib_reported" not in source.dataset[2027].person
    exported = UKSingleYearDataset.from_simulation(source, 2027)
    # policyengine.py joins the year it takes to the years before it.
    joined = UKMultiYearDataset(
        datasets=[source.dataset[year].copy() for year in (2025, 2026, 2027)]
    )
    for dataset in (None, exported, joined):
        simulation = source if dataset is None else Simulation(dataset=dataset)
        assert simulation.calculate("jsa_contrib", 2027).item() == pytest.approx(
            639.82, abs=0.01
        )


def test_a_core_file_uses_an_age_entered_for_the_award_year(tmp_path):
    # At 25 in 2026-27, ten weeks are £95.55 x 10. The file's later `age` isn't
    # read, as on main, so the award year's age is entered for the award.
    years = {
        year: _with_person_facts(
            _observation(year, JSA_WEEKS, 10), {**JSA_FACTS, "age": age}
        )
        for year, age in ((2025, 24), (2026, 25))
    }
    direct = Simulation(dataset=UKMultiYearDataset(datasets=list(years.values())))
    later = {(name, 2026): years[2026].person[name] for name in ("age", JSA_WEEKS)}
    later["jsa_contrib_assessed_age", 2026] = [25.0]
    core = Simulation(dataset=_core_file(tmp_path / "age.h5", years[2025], later))

    assert direct.calculate("jsa_contrib", 2026).item() == pytest.approx(
        955.50, abs=0.01
    )
    assert core.calculate("jsa_contrib", 2026).item() == pytest.approx(955.50, abs=0.01)


def test_resetting_uprating_drops_the_facts_of_a_changed_household():
    # A limit: a reset matches whole records. The same person has household 7 in
    # 2026, so that year's £200 a week is dropped and 2025's £0 holds in 2027.
    earnings = "jsa_contrib_assessed_weekly_net_earnings"

    def moved(weeks):
        dataset = _with_person_facts(
            _observation(2026, JSA_WEEKS, weeks), {earnings: 200.0}
        )
        dataset.person["person_household_id"] = 7
        dataset.household["household_id"] = 7
        return UKMultiYearDataset(
            datasets=[
                _with_person_facts(
                    _observation(2025, JSA_WEEKS, 0), {**JSA_FACTS, earnings: 0.0}
                ),
                dataset,
                _observation(2027, JSA_WEEKS, 10),
            ]
        )

    dataset = moved(None)
    dataset.reset_uprating()
    simulation = Simulation(dataset=apply_uprating(dataset, parameters))
    rate = system.parameters("2027-04-06").gov.dwp.JSA.contrib.amount_over_25
    assert simulation.calculate(earnings, 2027).item() == 0
    assert simulation.calculate("jsa_contrib", 2027).item() == pytest.approx(
        round(rate, 2) * 10, abs=0.01
    )

    with pytest.raises(UKDatasetContractError):
        moved(10).reset_uprating()


def test_a_fact_entered_for_everyone_in_a_situation_reaches_each_person():
    # Entering a fact for one person fills that year's default for the others,
    # so someone changing it means entering it for all of them.
    def person(weeks, switch):
        return {
            "age": {2025: 40, 2026: 40},
            **{name: {2025: True} for name in JSA_FACTS},
            "jsa_contrib_use_assessed_award": {2025: True, 2026: switch},
            JSA_WEEKS: weeks,
        }

    simulation = Simulation(
        situation={
            "people": {
                "a": person({2025: 16, 2026: 10}, True),
                "b": person({2025: 26, 2026: 0}, False),
            },
            "benunits": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
            "households": {"home": {"members": ["a", "b"]}},
        }
    )
    assert simulation.calculate("jsa_contrib", 2026).tolist() == pytest.approx(
        [955.50, 0], abs=0.01
    )


@pytest.mark.parametrize("saved", [None, "before uprating", "after uprating"])
@pytest.mark.parametrize(
    "report, supplied, award",
    # CPI takes 600 to 639.82 and 700 to 746.45 in two years.
    [
        (600.0, None, 639.82),
        (700.0, None, 746.45),
        (0.0, None, 0.0),
        (600.0, 0.0, 0.0),
        (0.0, 955.5, 955.5),
    ],
)
def test_a_saved_dataset_projects_reports_as_one_in_memory(
    tmp_path, saved, report, supplied, award
):
    # Only missing reports project from the first year. A file needs no
    # mark. The switch is on in 2026, with no weeks, and off in 2027.
    switch, reported = "jsa_contrib_use_assessed_award", "jsa_contrib_reported"

    def through_a_file(dataset, when):
        if saved != when:
            return dataset
        dataset.save(str(tmp_path / "years.h5"))
        return UKMultiYearDataset(str(tmp_path / "years.h5"))

    dataset = UKMultiYearDataset(
        datasets=[
            _with_person_facts(
                _observation(2025, JSA_WEEKS, 0),
                {**JSA_FACTS, switch: False, reported: 600.0},
            ),
            _with_person_facts(_observation(2026, JSA_WEEKS), {switch: True}),
            _with_person_facts(_observation(2027, reported, supplied), {switch: False}),
        ]
    )
    dataset.reset_uprating()
    dataset = through_a_file(dataset, "before uprating")
    dataset = through_a_file(apply_uprating(dataset, parameters), "after uprating")
    dataset[2025].person[reported] = report
    dataset.reset_uprating()
    simulation = Simulation(dataset=apply_uprating(dataset, parameters))
    assert simulation.calculate("jsa_contrib", 2026).item() == 0
    assert simulation.calculate("jsa_contrib", 2027).item() == pytest.approx(
        award, abs=0.01
    )


def _award_simulation(route, base, later):
    if route == "core":
        from unittest.mock import Mock

        from policyengine_core.data import Dataset

        data = {}
        for year in (base, later):
            for name, values in year.load().items():
                if values.dtype.kind in "OU":
                    values = system.variables[name].possible_values.encode(
                        np.asarray(values)
                    )
                data.setdefault(name, {})[str(year.time_period)] = values
        return Simulation(
            dataset=Mock(spec=Dataset, file_path=None, load_dataset=lambda: data)
        )
    years = UKMultiYearDataset(datasets=[base, later])
    years.reset_uprating()
    return Simulation(dataset=apply_uprating(years, parameters))


@pytest.mark.parametrize("route", ["reset", "core"])
def test_later_bsp_does_not_double_the_report(route):
    def award(year):
        return _with_person_facts(
            _observation(year, "bsp_reported", 1400.0 if year == 2025 else 0.0),
            {
                "war_widows_pension_reported": 0.0,
                "widowed_parents_allowance_reported": 0.0,
                "bsp_add_calculated_award": year == 2026,
                "bsp_higher_instalments": 4 if year == 2026 else 0,
                "bsp_standard_instalments": 0,
                "bsp_instalments_received_before_year": 4 if year == 2026 else 0,
            },
        )

    sim = _award_simulation(route, award(2025), award(2026))
    # Main keeps the report alone. Four higher instalments would also give £1,400.
    assert sim.calculate("bsp", 2026).item() == 1400
    assert sim.calculate("bsp_calculated", 2026).item() == 0


@pytest.mark.parametrize("route", ["reset", "core"])
@pytest.mark.parametrize("first, second", [(0.0, 955.50), (600.0, 0.0), (None, 955.50)])
def test_return_to_reported_jsa(route, first, second):
    report = "jsa_contrib_reported"
    base = _with_person_facts(
        _observation(2025, report, first), {**JSA_FACTS, JSA_WEEKS: 10, "age": 40}
    )
    later = _with_person_facts(
        _observation(2026, report, second),
        {"jsa_contrib_use_assessed_award": False, "age": 40},
    )
    sim = _award_simulation(route, base, later)
    assert sim.calculate("jsa_contrib", 2026).item() == pytest.approx(second, abs=0.01)


@pytest.mark.parametrize("route", ["reset", "core"])
@pytest.mark.parametrize(
    "entered, award",
    [
        # A limit: without an age for the award, both routes keep the first
        # year's 24, which gives £75.65 x 10.
        (None, 756.50),
        (0, 756.50),
        (24, 756.50),
        # From 25: £95.55 x 10.
        (25, 955.50),
    ],
)
def test_turning_25_with_ten_new_weeks(route, entered, award):
    base = _with_person_facts(
        _observation(2025, JSA_WEEKS, 13), {**JSA_FACTS, "age": 24}
    )
    later = _with_person_facts(_observation(2026, JSA_WEEKS, 10), {"age": 25})
    if entered is not None:
        later.person["jsa_contrib_assessed_age"] = float(entered)
    sim = _award_simulation(route, base, later)
    assert sim.calculate("age", 2026).item() == 24
    assert sim.calculate("jsa_contrib", 2026).item() == pytest.approx(award, abs=0.01)
    # The age belongs to 2026, so 2027 has none of its own.
    assert sim.calculate("jsa_contrib_assessed_age", 2027).item() == 0


@pytest.mark.parametrize("saved", [False, True], ids=["memory", "file"])
@pytest.mark.parametrize("corrected", ["2026", "both years, and reset again"])
@pytest.mark.parametrize("route", ["reset", "core"])
def test_a_corrected_age_sets_the_rate(tmp_path, route, corrected, saved):
    # Ten weeks in each year, with an age of 24 by mistake. At 26, 2026-27 pays
    # £95.55 x 10.
    years = [
        _with_person_facts(_observation(year, JSA_WEEKS, 10), {**JSA_FACTS, "age": 24})
        for year in (2025, 2026)
    ]
    simulation = _award_simulation(route, *years)
    # £75.65 x 10.
    assert simulation.calculate("jsa_contrib", 2026).item() == pytest.approx(
        756.50, abs=0.01
    )
    dataset = simulation.dataset
    if saved:
        dataset.save(str(tmp_path / "years.h5"))
        dataset = UKMultiYearDataset(str(tmp_path / "years.h5"))
    dataset[2026].person["age"] = 26
    if corrected != "2026":
        dataset[2025].person["age"] = 25
        dataset.reset_uprating()
        dataset = apply_uprating(dataset, parameters)
    simulation = Simulation(dataset=dataset)
    assert simulation.calculate("jsa_contrib", 2026).item() == pytest.approx(
        955.50, abs=0.01
    )


@pytest.mark.parametrize("route", ["reset", "core", "projection"])
def test_a_saved_file_holds_only_columns_that_someone_entered(tmp_path, route):
    base = _with_person_facts(
        _observation(2025, JSA_WEEKS, 13),
        {**JSA_FACTS, "jsa_contrib_reported": 0.0, "age": 24},
    )
    later = _with_person_facts(_observation(2026, JSA_WEEKS, 10), {"age": 25})
    if route == "projection":
        simulation = Simulation(dataset=base)
    else:
        simulation = _award_simulation(route, base, later)
    for year in (2025, 2026, 2027):
        simulation.calculate("jsa_contrib", year)

    simulation.dataset.save(str(tmp_path / "years.h5"))
    saved = UKMultiYearDataset(str(tmp_path / "years.h5"))
    for year in saved.years:
        assert not set(saved[year].person) - set(base.person)
        assert (JSA_WEEKS in saved[year].person) == (
            year == 2025 or (year == 2026 and route != "projection")
        )
    # A single year too, once the awards have been worked out.
    for year in (2025, 2026, 2027):
        exported = UKSingleYearDataset.from_simulation(simulation, year)
        assert not set(exported.person) - set(base.person)


def test_an_age_entered_for_one_claimant_leaves_the_others_rate():
    # Both are 25 or over in 2026-27, so each has £95.55 x 10. Entering an age
    # for one fills the other's with zero, which means that none was entered.
    def person(age, **award):
        return {
            "age": {2026: age, 2027: age},
            **{name: {2026: True} for name in JSA_FACTS},
            JSA_WEEKS: {2026: 10, 2027: 10},
            **award,
        }

    simulation = Simulation(
        situation={
            "people": {
                "a": person(24, jsa_contrib_assessed_age={2026: 25}),
                "b": person(40),
            },
            "benunits": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
            "households": {"home": {"members": ["a", "b"]}},
        }
    )
    assert simulation.calculate("jsa_contrib", 2026).tolist() == pytest.approx(
        [955.50, 955.50], abs=0.01
    )
    # The age was entered for 2026 alone, so 2027 uses the model's 24.
    contrib = system.parameters("2027-04-06").gov.dwp.JSA.contrib
    assert simulation.calculate("jsa_contrib", 2027).tolist() == pytest.approx(
        [contrib.amount_18_24 * 10, contrib.amount_over_25 * 10], abs=0.01
    )


@pytest.mark.parametrize("route", ["reset", "core"])
def test_award_ages_and_reports_follow_person_ids(route):
    base = _two_people(age=[24, 40], jsa_contrib_reported=[0.0, 600.0])
    later = _two_people(
        age=[41, 25],
        jsa_contrib_assessed_age=[41.0, 25.0],
        jsa_contrib_use_assessed_award=[False, True],
        jsa_contrib_reported=[123.0, 0.0],
        **{JSA_WEEKS: [0, 10]},
    )
    later.time_period = "2026"
    for name in ("person_id", "person_benunit_id", "person_household_id"):
        later.person[name] = [2, 1]
    sim = _award_simulation(route, base, later)
    assert sim.calculate("jsa_contrib_assessed_age", 2026).tolist() == [25, 41]
    assert sim.calculate("jsa_contrib", 2026).tolist() == pytest.approx(
        [955.50, 123.0], abs=0.01
    )


def test_supplied_report_after_a_gap_with_the_switch_still_off():
    report = "jsa_contrib_reported"
    years = UKMultiYearDataset(
        datasets=[
            _with_person_facts(_observation(2025, JSA_WEEKS, 10), JSA_FACTS),
            _observation(2026, "jsa_contrib_use_assessed_award", False),
            _observation(2027, report),
            _observation(2028, report, 123.0),
        ]
    )
    years.reset_uprating()
    assert apply_uprating(years, parameters)[2028].person[report].tolist() == [123.0]
