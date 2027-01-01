"""A restored RPI rate feeds one last private pension rise, not another pay rise."""

from itertools import product

import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.parameters.gov.economic_assumptions.create_economic_assumption_indices import (
    last_year,
)

RPI = "gov.economic_assumptions.yoy_growth.obr.rpi"


def test_london_worker_keeps_the_same_employment_income():
    sim = Simulation(
        situation={
            "people": {
                "worker": {
                    "age": {2080: 40},
                    "employment_income_before_lsr": {2080: 10_000},
                }
            },
            "benunits": {"family": {"members": ["worker"]}},
            "households": {"home": {"members": ["worker"], "region": {2080: "LONDON"}}},
        },
        scenario=Scenario(parameter_changes={RPI: {"2079": 0.03}}),
    )
    # Pay holds at £10,000, less the model's 0.16% salary sacrifice adjustment.
    assert sim.calculate("employment_income", 2081)[0] == pytest.approx(9_984, abs=0.01)
    assert sim.calculate("employment_income_before_lsr", 2081)[0] == pytest.approx(
        10_000, abs=0.01
    )


@pytest.mark.parametrize(
    "year, rate",
    [
        (2073, 0.03),
        (2078, 0.0299),
        (2079, 0.03),
        (2080, 0.0301),
        (2079, 0.0499),
        (2079, 0.05),
        (2079, 0.0501),
    ],
)
def test_january_restoration_extends_only_pensions(year, rate):
    regions = ("LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND")
    cases = list(product(regions, (40, 75), (9999.99, 10000, 10000.01)))
    people, families, homes = {}, {}, {}
    restored = year + 1
    for i, (region, age, pay) in enumerate(cases):
        name = str(i)
        people[name] = {
            "age": {restored: age},
            "employment_income_before_lsr": {restored: pay},
        }
        if age == 75:
            people[name]["private_pension_income"] = {restored: 1000}
        families[name] = {"members": [name]}
        homes[name] = {"members": [name], "region": {restored: region}}

    sim = Simulation(
        situation={"people": people, "benunits": families, "households": homes},
        scenario=Scenario(parameter_changes={RPI: {str(year): rate}}),
    )
    indices = sim.tax_benefit_system.parameters.gov.economic_assumptions.indices.obr
    pension = indices.private_pension_index
    assert last_year(pension) == restored + 1
    assert pension(restored) == round(pension(year) * (1 + min(rate, 0.05)), 5)
    # The long-run RPI rate resumes at 2.39% in January.
    assert pension(restored + 1) == round(pension(restored) * 1.0239, 5)
    assert last_year(indices.average_earnings) == last_year(indices.rpi) == restored
    for target in (restored + 1, restored + 2):
        assert sim.calculate("employment_income_before_lsr", target) == pytest.approx(
            [pay for _, _, pay in cases], abs=0.01
        )
        assert sim.calculate("private_pension_income", target) == pytest.approx(
            [1023.90 if age == 75 else 0 for _, age, _ in cases], abs=0.01
        )
