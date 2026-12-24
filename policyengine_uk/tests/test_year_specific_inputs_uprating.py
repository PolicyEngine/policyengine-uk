"""Uprating preserves each year's own inputs and drops inherited copies."""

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
    reported = simulation.calculate("jsa_contrib_reported", 2026).item()
    assert reported >= 600
    assert simulation.calculate("jsa_contrib", 2026).item() == reported
    assert simulation.calculate("bsp_calculated", 2026).item() == 0


MATERNITY_WEEKS = "maternity_allowance_assessed_payable_weeks"
MATERNITY_FACTS = {
    "maternity_allowance_use_assessed_award": True,
    "maternity_allowance_assessed_basis": "AVERAGE_EARNINGS",
    "maternity_allowance_assessed_weeks_in_work": 40,
    "maternity_allowance_assessed_average_weekly_earnings": 310.0,
}


def test_a_projected_dataset_pays_maternity_allowance_weeks_once():
    # 90% of £310 is over the 2026-27 standard rate: £194.32 x 39 = £7,578.48.
    source = _with_person_facts(
        _observation(2026, MATERNITY_WEEKS, 39), MATERNITY_FACTS
    )
    simulation = Simulation(
        dataset=extend_single_year_dataset(source, parameters, end_year=2028)
    )

    assert simulation.calculate("maternity_allowance", 2026).item() == pytest.approx(
        7_578.48, abs=0.01
    )
    for year in (2027, 2028):
        switch = "maternity_allowance_use_assessed_award"
        assert simulation.calculate(switch, year).item()
        assert simulation.calculate("maternity_allowance", year).item() == 0


def test_resetting_uprating_keeps_each_years_maternity_allowance_facts():
    # Two awards. 2025-26: the last 20 weeks of one at £187.18 are £3,743.60.
    # 2026-27: the first 19 weeks of another, on average earnings of £150, at
    # 90% of them (£135) are £2,565.
    earnings = "maternity_allowance_assessed_average_weekly_earnings"
    dataset = UKMultiYearDataset(
        datasets=[
            _with_person_facts(
                _observation(2025, MATERNITY_WEEKS, 20), MATERNITY_FACTS
            ),
            _with_person_facts(
                _observation(2026, MATERNITY_WEEKS, 19), {earnings: 150.0}
            ),
        ]
    )
    dataset.reset_uprating()
    simulation = Simulation(dataset=apply_uprating(dataset, parameters))

    for year, award in ((2025, 3_743.60), (2026, 2_565.00)):
        assert simulation.calculate(
            "maternity_allowance", year
        ).item() == pytest.approx(award, abs=0.01)


WPA_WEEKS = "widowed_parents_allowance_assessed_payable_weeks"
WPA_FACTS = {
    "widowed_parents_allowance_use_assessed_award": True,
    "widowed_parents_allowance_assessed_conditions_met": True,
    "widowed_parents_allowance_assessed_partner_death_date": "2016-05-10",
}


def test_a_projected_dataset_pays_widowed_parents_allowance_weeks_once():
    # 2026-27: £156.65 x 52 = £8,145.80. A later year needs its own weeks,
    # because the child may have grown up.
    source = _with_person_facts(_observation(2026, WPA_WEEKS, 52), WPA_FACTS)
    simulation = Simulation(
        dataset=extend_single_year_dataset(source, parameters, end_year=2028)
    )

    award = "widowed_parents_allowance"
    assert simulation.calculate(award, 2026).item() == pytest.approx(8_145.80, abs=0.01)
    for year in (2027, 2028):
        assert simulation.calculate(f"{award}_use_assessed_award", year).item()
        assert simulation.calculate(award, year).item() == 0


def test_resetting_uprating_keeps_each_years_widowed_parents_allowance_facts():
    # 2025-26: £150.90 x 52 = £7,846.80. 2026-27, with £10 a week of additional
    # pension and 30 weeks: (£156.65 + £10) x 30 = £4,999.50.
    pension = "widowed_parents_allowance_assessed_weekly_additional_pension"
    dataset = UKMultiYearDataset(
        datasets=[
            _with_person_facts(
                _observation(2025, WPA_WEEKS, 52), {**WPA_FACTS, pension: 0.0}
            ),
            _with_person_facts(_observation(2026, WPA_WEEKS, 30), {pension: 10.0}),
        ]
    )
    dataset.reset_uprating()
    simulation = Simulation(dataset=apply_uprating(dataset, parameters))

    for year, award in ((2025, 7_846.80), (2026, 4_999.50)):
        assert simulation.calculate(
            "widowed_parents_allowance", year
        ).item() == pytest.approx(award, abs=0.01)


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
