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


def test_a_projected_dataset_pays_bereavement_instalments_once():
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
    assert simulation.calculate("bsp_calculated", 2027).item() == 0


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
    # Each switch is on in 2025 and off in 2026, so 2026 pays what was reported
    # and no calculated award, though it holds weeks and instalments.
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
    # 2026's own report, not 2025's grown by a year.
    assert simulation.calculate("jsa_contrib", 2026).item() == 600
    assert simulation.calculate("bsp_calculated", 2026).item() == 0


def test_no_assessed_award_fact_is_uprated():
    # reset_uprating undoes uprating, so a fact that it keeps must have none.
    mapped = {
        name
        for names in economic_assumptions._uprating_index_map().values()
        for name in names
    }
    assert not mapped & ASSESSED_AWARD_FACTS
    for name in ASSESSED_AWARD_FACTS:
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
        {"jsa_contrib_assessed_weekly_net_earnings": 20.0},
        {
            "bsp_add_calculated_award": False,
            "bsp_higher_instalments": 0,
            # The default, for "not known".
            "bsp_instalments_received_before_year": -1,
        },
    ],
    ids=["switch", "zero weeks", "earnings", "zero instalments"],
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
    # Person 1: three instalments of £100. Person 2: £3,500 and two of £350.
    assert simulation.calculate("bsp_calculated", 2026).tolist() == [300, 4_200]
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


def test_a_zero_count_stops_an_exported_dataset_paying_carried_weeks():
    # A single-year export gives each input its value in that year, carried
    # forward or not, so its reader enters that year's own weeks.
    source = _with_person_facts(_observation(2025, JSA_WEEKS, 26), JSA_FACTS)
    exported = UKSingleYearDataset.from_simulation(Simulation(dataset=source), 2026)
    assert exported.person[JSA_WEEKS].tolist() == [26]
    exported.person[JSA_WEEKS] = 0

    assert Simulation(dataset=exported).calculate("jsa_contrib", 2026).item() == 0


JSA_SWITCH = "jsa_contrib_use_assessed_award"
JSA_REPORT = "jsa_contrib_reported"


def _simulation(route, path, years):
    """The same yearly records loaded directly, after a reset, or by Core."""
    if route == "core":
        first = min(years)
        later = {
            (name, year): values
            for year, dataset in years.items()
            if year != first
            for name, values in dataset.person.items()
            if name in {JSA_SWITCH, JSA_REPORT, JSA_WEEKS, "person_id"}
        }
        file = _core_file(path / "years.h5", years[first], later)
        return Simulation(dataset=file)
    dataset = UKMultiYearDataset(datasets=list(years.values()))
    if route == "reset":
        dataset.reset_uprating()
        dataset = apply_uprating(dataset, parameters)
    return Simulation(dataset=dataset)


def _cpi_growth(year):
    index = parameters.gov.economic_assumptions.indices.obr.consumer_price_index
    return index(f"{year}-01-01") / index(f"{year - 1}-01-01")


@pytest.mark.parametrize("route", ["direct", "reset", "core"])
@pytest.mark.parametrize(
    "weeks, reports, awards",
    [
        # Ten weeks are £92.05 x 10 = £920.50 in 2025-26 and £95.55 x 10 =
        # £955.50 in 2026-27, here entered as a report. In 2027 a year without
        # a report has 2026's, grown.
        (0, (600.0, 0.0, None), (0, 0, 0)),
        (10, (0.0, 955.50, None), (920.50, 955.50, "grown")),
        (10, (600.0, 0.0, 955.50), (920.50, 0, 955.50)),
        (10, (0.0, 955.50, 0.0), (920.50, 955.50, 0)),
        (10, (None, 955.50, 0.0), (920.50, 955.50, 0)),
    ],
)
def test_someone_who_goes_back_to_reports_has_their_own(
    tmp_path, route, weeks, reports, awards
):
    years = {}
    for year, report in zip((2025, 2026, 2027), reports):
        facts = {} if report is None else {JSA_REPORT: report}
        if year == 2025:
            facts |= {**JSA_FACTS, JSA_WEEKS: weeks}
        elif year == 2026:
            facts[JSA_SWITCH] = False
        years[year] = _with_person_facts(_observation(year, JSA_WEEKS), facts)
    simulation = _simulation(route, tmp_path, years)

    for year, award in zip(years, awards):
        if award == "grown":
            award = 955.50 * _cpi_growth(year)
        assert simulation.calculate("jsa_contrib", year).item() == pytest.approx(
            award, abs=0.01
        )


@pytest.mark.parametrize("route", ["direct", "reset", "core"])
@pytest.mark.parametrize("first_switch", [True, False])
def test_a_report_given_beside_an_assessed_award_is_the_latest_one(
    tmp_path, route, first_switch
):
    # 2026 pays ten assessed weeks at £95.55 and also holds a report of £500.
    # 2027 goes back to reports without one, so it has £500 grown, not £600.
    facts = {**JSA_FACTS, JSA_SWITCH: first_switch, JSA_REPORT: 600.0}
    years = {
        2025: _with_person_facts(_observation(2025, JSA_WEEKS, 0), facts),
        2026: _with_person_facts(
            _observation(2026, JSA_WEEKS, 10), {JSA_SWITCH: True, JSA_REPORT: 500.0}
        ),
        2027: _with_person_facts(_observation(2027, JSA_WEEKS), {JSA_SWITCH: False}),
    }
    simulation = _simulation(route, tmp_path, years)

    for year, award in ((2026, 955.50), (2027, 500 * _cpi_growth(2027))):
        assert simulation.calculate("jsa_contrib", year).item() == pytest.approx(
            award, abs=0.01
        )


@pytest.mark.parametrize("route", ["reset", "core"])
def test_one_persons_own_report_leaves_another_persons_projection(tmp_path, route):
    # Person 2 never uses an assessed award, so their later report is projected
    # from 2025, to the last bit, whatever person 1 does.
    def awards(first_switch):
        first = _two_people(
            **{JSA_SWITCH: [first_switch, False], JSA_REPORT: [600.0, 733.37]}
        )
        years = {2025: first}
        for year in (2026, 2027):
            years[year] = _two_people(**{JSA_SWITCH: False, JSA_REPORT: [50.0, 1.0]})
            years[year].time_period = str(year)
        simulation = _simulation(route, tmp_path, years)
        return [simulation.calculate("jsa_contrib", y).tolist() for y in (2026, 2027)]

    for (left, other), (_, alone) in zip(awards(True), awards(False)):
        assert left == 50
        assert other == alone
        assert other > 733.37


def test_a_core_file_matches_own_reports_with_their_people(tmp_path):
    base = _two_people(**{JSA_WEEKS: [10, 10], JSA_REPORT: [600.0, 700.0]})
    later = {
        (JSA_SWITCH, 2026): [False, False],
        # Person 2 comes first in 2027, and person 1 has no record in 2028.
        ("person_id", 2027): [2, 1],
        (JSA_REPORT, 2027): [20.0, 10.0],
        ("person_id", 2028): [3, 2],
        (JSA_REPORT, 2028): [5.0, 0.0],
        # After the last projected year.
        (JSA_REPORT, 2040): [0.0, 40.0],
    }
    simulation = Simulation(dataset=_core_file(tmp_path / "own.h5", base, later))

    def awards(year):
        return pytest.approx(
            simulation.calculate("jsa_contrib", year).tolist(), abs=0.01
        )

    # 2026 has no report, so 2025's is grown.
    assert awards(2026) == [600 * _cpi_growth(2026), 700 * _cpi_growth(2026)]
    assert awards(2027) == [10, 20]
    assert awards(2028) == [10 * _cpi_growth(2028), 0]
    assert awards(2040) == [0, 40]


def test_own_reports_stay_after_a_second_reset():
    def year(period, facts):
        return _with_person_facts(_observation(period, JSA_WEEKS), facts)

    dataset = UKMultiYearDataset(
        datasets=[
            year(2025, {**JSA_FACTS, JSA_REPORT: 600.0}),
            year(2026, {JSA_SWITCH: False, JSA_REPORT: 955.50}),
            year(2027, {}),
        ]
    )
    # Each reset grows 2027's report again.
    for _ in range(2):
        dataset.reset_uprating()
        dataset = apply_uprating(dataset, parameters)
        assert dataset[2026].person[JSA_REPORT].tolist() == [955.50]
        assert dataset[2027].person[JSA_REPORT].item() == pytest.approx(
            955.50 * _cpi_growth(2027), abs=0.01
        )

    # A projection from 2026 grows the report.
    projected = extend_single_year_dataset(dataset[2026], parameters, end_year=2027)
    assert projected[2027].person[JSA_REPORT].item() == pytest.approx(
        955.50 * _cpi_growth(2027), abs=0.01
    )


@pytest.mark.parametrize("entered", [0.0, 955.50])
@pytest.mark.parametrize("other_goes_back", [True, False])
def test_a_report_entered_between_two_resets_is_kept(entered, other_goes_back):
    # Person 2 has an assessed award of no weeks in 2025 and goes back to reports
    # in 2026. Person 1 does the same with a report of £50, or never uses one.
    first = _two_people(
        **{
            JSA_SWITCH: [other_goes_back, True],
            JSA_WEEKS: 0,
            JSA_REPORT: [600.0, 600.0],
        }
    )
    second = _two_people(**{JSA_SWITCH: False})
    if other_goes_back:
        second.person[JSA_REPORT] = [50.0, 60.0]
    second.time_period = "2026"
    third = _two_people(**{JSA_SWITCH: False})
    third.time_period = "2027"
    dataset = UKMultiYearDataset(datasets=[first, second, third])

    dataset.reset_uprating()
    dataset = apply_uprating(dataset, parameters)
    other = dataset[2027].person[JSA_REPORT].iloc[0]
    dataset[2027].person[JSA_REPORT] = [other, entered]
    for _ in range(2):
        dataset.reset_uprating()
        dataset = apply_uprating(dataset, parameters)
        awards = Simulation(dataset=dataset).calculate("jsa_contrib", 2027).tolist()
        assert awards == pytest.approx([other, entered], abs=0.01)

    # Person 1's is 2026's £50 grown, or 2025's £600 grown twice.
    grown = 50.0 if other_goes_back else 600 * _cpi_growth(2026)
    assert other == pytest.approx(grown * _cpi_growth(2027), abs=0.01)


def test_a_core_file_keeps_an_own_report_without_economic_assumptions(tmp_path):
    base = _with_person_facts(
        _observation(2025, JSA_WEEKS, 0), {**JSA_FACTS, JSA_REPORT: 600.0}
    )
    later = {(JSA_SWITCH, 2026): [False], (JSA_REPORT, 2026): [0.0]}
    simulation = Simulation(
        dataset=_core_file(tmp_path / "flat.h5", base, later),
        scenario=no_economic_assumptions,
    )

    for year in (2026, 2027):
        assert simulation.calculate("jsa_contrib", year).item() == 0


def test_a_core_file_uses_the_first_years_age_for_a_later_award(tmp_path):
    # A limit: the Core loader projects each person's age from the first year.
    # The person is 25 in 2026-27, when ten weeks are £95.55 x 10. The Core file
    # pays the rate under 25, £75.65 x 10.
    years = {
        year: _with_person_facts(
            _observation(year, JSA_WEEKS, 10), {**JSA_FACTS, "age": age}
        )
        for year, age in ((2025, 24), (2026, 25))
    }
    direct = Simulation(dataset=UKMultiYearDataset(datasets=list(years.values())))
    later = {(name, 2026): years[2026].person[name] for name in ("age", JSA_WEEKS)}
    core = Simulation(dataset=_core_file(tmp_path / "age.h5", years[2025], later))

    assert direct.calculate("jsa_contrib", 2026).item() == pytest.approx(
        955.50, abs=0.01
    )
    assert core.calculate("jsa_contrib", 2026).item() == pytest.approx(756.50, abs=0.01)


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
            JSA_SWITCH: {2025: True, 2026: switch},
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


def _switched_in_2026(origin, path, first_switch=False):
    """£600 for 2025 only, and later years that a reset, a projection or the
    Core loader filled. The switch is on in 2026 and off in 2027."""
    first = _with_person_facts(
        _observation(2025, JSA_WEEKS, 0),
        {**JSA_FACTS, JSA_SWITCH: first_switch, JSA_REPORT: 600.0},
    )
    later = {2026: not first_switch, 2027: False}
    if origin == "core":
        switches = {(JSA_SWITCH, year): [on] for year, on in later.items()}
        return Simulation(dataset=_core_file(path / "c.h5", first, switches)).dataset
    if origin == "projection":
        dataset = extend_single_year_dataset(first, parameters, end_year=2027)
        for year, on in later.items():
            dataset[year].person[JSA_SWITCH] = on
        return dataset
    years = [
        _with_person_facts(_observation(year, JSA_WEEKS), {JSA_SWITCH: on})
        for year, on in later.items()
    ]
    dataset = UKMultiYearDataset(datasets=[first, *years])
    dataset.reset_uprating()
    return apply_uprating(dataset, parameters)


def _set_growth(monkeypatch, growth):
    monkeypatch.setattr(economic_assumptions, "growth_rate", lambda *_, **__: growth)


ORIGINS = ["reset", "projection", "core"]


@pytest.mark.parametrize("origin", ORIGINS)
@pytest.mark.parametrize("typed", [False, True], ids=["left", "typed-again"])
@pytest.mark.parametrize(
    "change, award",
    [
        # £600 grown by CPI in 2026 and 2027 is £639.82.
        ("nothing", 639.82),
        # £700 in its place is £746.45, and a report of nothing stays nothing.
        (700.0, 746.45),
        (0.0, 0.0),
        # £600 x 1.5 x 1.5, and £600 x 0.5 x 0.5.
        ("50% growth", 1_350.0),
        ("prices halve", 150.0),
        ("two resets", 639.82),
    ],
)
def test_a_reset_projects_again_what_a_projection_wrote(
    monkeypatch, tmp_path, origin, typed, change, award
):
    dataset = _switched_in_2026(origin, tmp_path)
    if typed:
        # Someone who types in the projected amount gets the same figure.
        for year in (2026, 2027):
            amount = dataset[year].person[JSA_REPORT].item()
            dataset[year].person[JSA_REPORT] = [amount]
    if isinstance(change, float):
        dataset[2025].person[JSA_REPORT] = change
    elif change == "50% growth":
        _set_growth(monkeypatch, 0.5)
    elif change == "prices halve":
        _set_growth(monkeypatch, -0.5)
    for _ in range(2 if change == "two resets" else 1):
        dataset.reset_uprating()
    dataset = apply_uprating(dataset, parameters)

    assert Simulation(dataset=dataset).calculate(
        "jsa_contrib", 2027
    ).item() == pytest.approx(award, abs=0.01)


@pytest.mark.parametrize("origin", ORIGINS)
def test_a_report_corrected_to_nothing_pays_nothing_in_later_years(origin, tmp_path):
    # The switch is on in 2025 and off after that.
    dataset = _switched_in_2026(origin, tmp_path, first_switch=True)
    dataset[2025].person[JSA_REPORT] = 0.0
    dataset.reset_uprating()
    simulation = Simulation(dataset=apply_uprating(dataset, parameters))
    for year in (2025, 2026, 2027):
        assert simulation.calculate("jsa_contrib", year).item() == 0


@pytest.mark.parametrize("origin", ["reset", "projection"])
@pytest.mark.parametrize("seed", range(4))
def test_drawn_datasets_keep_what_was_entered_and_project_the_rest(origin, seed):
    # The expected reports are worked out here from what each person entered.
    rng = np.random.default_rng(seed)
    people, years = 60, list(range(2025, 2030))
    ids = rng.permutation(people) + 1

    def draw_reports():
        return np.where(rng.random(people) < 0.3, 0, rng.integers(1, 5_000, people))

    def table(year, **columns):
        return UKSingleYearDataset(
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    **columns,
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
            fiscal_year=year,
        )

    first = draw_reports().astype(float)
    switches = {year: rng.random(people) < 0.25 for year in years}
    source = table(2025, **{JSA_REPORT: first, JSA_SWITCH: switches[2025]})
    if origin == "projection":
        dataset = extend_single_year_dataset(source, parameters, end_year=2029)
        for year in years[1:]:
            dataset[year].person[JSA_SWITCH] = switches[year]
    else:
        later = [table(year, **{JSA_SWITCH: switches[year]}) for year in years[1:]]
        dataset = UKMultiYearDataset(datasets=[source, *later])
        dataset.reset_uprating()
        dataset = apply_uprating(dataset, parameters)

    entered = {}
    for resets in (1, 2):
        # Correct some first-year reports, and enter some later ones.
        first = np.where(rng.random(people) < 0.3, draw_reports(), first)
        dataset[2025].person[JSA_REPORT] = first
        for year in years[1:]:
            values = dataset[year].person[JSA_REPORT].to_numpy(copy=True)
            now = rng.random(people) < 0.15
            values[now] = draw_reports()[now] + 0.25
            dataset[year].person[JSA_REPORT] = values
            was, old = entered.get(year, (np.zeros(people, bool), values))
            entered[year] = was | now, np.where(now, values, old)
        for _ in range(resets):
            dataset.reset_uprating()
        dataset = apply_uprating(dataset, parameters)

        expected, used = first, switches[2025]
        for year in years[1:]:
            used = used | switches[year]
            typed, amounts = entered[year]
            own = used & typed
            expected = np.where(own, amounts, expected * _cpi_growth(year))
            # An entry made before the person used an assessed award is dropped.
            entered[year] = own, amounts
            stored = dataset[year].person[JSA_REPORT].to_numpy()
            np.testing.assert_allclose(stored, expected, rtol=1e-5, atol=0.01)


def test_a_saved_dataset_has_only_its_own_columns_and_the_same_results(tmp_path):
    first = _two_people(**{JSA_SWITCH: [True, False], JSA_REPORT: [600.0, 700.0]})
    second = _two_people(**{JSA_SWITCH: False, JSA_REPORT: [955.50, 20.0]})
    second.time_period = "2026"
    third = _two_people(**{JSA_SWITCH: False})
    third.time_period = "2027"
    dataset = UKMultiYearDataset(datasets=[first, second, third])
    dataset.reset_uprating()
    dataset = apply_uprating(dataset, parameters)
    dataset.save(str(tmp_path / "years.h5"))
    dataset[2026].save(str(tmp_path / "year.h5"))
    dataset[2027].person.to_csv(tmp_path / "year.csv", index=False)

    given = set(first.person.columns)
    loaded = UKMultiYearDataset(str(tmp_path / "years.h5"))
    for year in (2025, 2026, 2027):
        assert set(loaded[year].person.columns) == given
        assert not loaded[year].person.attrs
    assert set(pd.read_csv(tmp_path / "year.csv").columns) == given
    assert set(UKSingleYearDataset(str(tmp_path / "year.h5")).person.columns) == given
    for file in ("years.h5", "year.h5", "year.csv"):
        assert b"projected" not in (tmp_path / file).read_bytes().replace(
            b"savings_income_projection", b""
        )

    def awards(data):
        simulation = Simulation(dataset=data)
        return [simulation.calculate("jsa_contrib", y).tolist() for y in loaded.years]

    before = awards(dataset)
    assert before[1] == pytest.approx([955.50, 700 * _cpi_growth(2026)], abs=0.01)
    assert awards(loaded) == before
    # Nothing has changed, so a reset gives both the same figures again.
    for data in (dataset, loaded):
        data.reset_uprating()
        for left, right in zip(awards(apply_uprating(data, parameters)), before):
            assert left == pytest.approx(right, abs=0.01)


def test_a_loaded_dataset_keeps_projected_reports_and_warns(tmp_path):
    # A limit: a file doesn't say which reports a projection wrote. £600 for 2025
    # becomes £700. The dataset in memory projects it to 2027, £746.45. The one
    # from the file keeps the £639.82 that £600 had grown to.
    dataset = _switched_in_2026("reset", tmp_path)
    dataset.save(str(tmp_path / "years.h5"))
    loaded = UKMultiYearDataset(str(tmp_path / "years.h5"))

    def award(data):
        data[2025].person[JSA_REPORT] = 700.0
        data.reset_uprating()
        simulation = Simulation(dataset=apply_uprating(data, parameters))
        return simulation.calculate("jsa_contrib", 2027).item()

    assert award(dataset) == pytest.approx(746.45, abs=0.01)
    # Without the later years' column the loaded one projects again too.
    cleared = loaded.copy()
    for year in (2026, 2027):
        del cleared[year].person[JSA_REPORT]
    assert award(cleared) == pytest.approx(746.45, abs=0.01)
    with pytest.warns(UserWarning, match="doesn't say whether someone entered"):
        assert award(loaded) == pytest.approx(639.82, abs=0.01)
