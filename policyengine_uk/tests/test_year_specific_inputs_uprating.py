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
