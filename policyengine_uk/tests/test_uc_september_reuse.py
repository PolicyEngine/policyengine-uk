"""September branches reuse only amounts they would calculate identically."""

import numpy as np
import pytest
from policyengine_core.periods import period

from policyengine_uk.tests.test_uc_september_repair import families
from policyengine_uk.utils import uc_september


@pytest.mark.parametrize("year", [2016, 2021, 2023, 2026])
def test_annual_results_in_each_part(year):
    regions = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
    cases = [
        (pay, [(age, pupil, 2400)], 0, region)
        for region in regions
        for age in (15, 16)
        for pay, pupil in ((18000, False), (None, True))
    ]
    sim = families(year, cases)
    names = uc_september.ANNUAL_RESULTS
    for name in names:
        sim.calculate(name, year)
    seen = []

    def check(group):
        part = group.simulation
        if part is not sim:
            months = part.get_array(uc_september.PERIODS, year)
            seen.append(months[1])
            independent = families(year, [c for c in cases if c[1][0][0] == 16])
            independent.set_input(uc_september.PERIODS, year, months.copy())
            for name in names:
                actual = part.get_array(name, year)
                assert actual is not None, name
                expected = independent.calculate(name, year)
                whole = sim.get_array(name, year)
                selected = np.tile([False, False, True, True], 4)
                if len(whole) != len(cases):
                    selected = selected[sim.populations["benunit"].members_entity_id]
                assert whole[selected].tobytes() == expected.tobytes(), name
                assert actual.dtype == expected.dtype, name
                assert actual.tobytes() == expected.tobytes(), name
        return np.zeros(group.count)

    uc_september.september_parts(sim.populations["benunit"], period(year), check)
    assert seen == [12, 0]


def test_only_leavers_and_families_paying_for_care_split(monkeypatch):
    cases = [
        (27000, [(16, pupil, cost)], 0, "SCOTLAND")
        for pupil, cost in [(True, 0)] * 17 + [(False, 0)] * 2 + [(True, 7500)]
    ]
    cases.append((12000, [(16, True, 0)], 7290, "WALES"))

    def run():
        sim = families(2026, cases)
        sim.calculate("household_net_income", 2026)
        sim.calculate("uc_maximum_childcare_element_amount", 2026)
        return sim

    fast = run()
    sizes = [
        branch.populations["household"].count
        for branch in getattr(fast, uc_september.SHARED_CALCULATIONS).values()
        if branch.get_array(uc_september.PERIODS, 2026) is not None
    ]
    assert sorted(sizes) == [3, 3]
    monkeypatch.setattr(uc_september, "needs_split", lambda person, period, mask: mask)
    full = run()
    for name in full.tax_benefit_system.variables:
        expected = full.get_array(name, 2026)
        actual = fast.get_array(name, 2026)
        if expected is not None and actual is not None:
            assert actual.dtype == expected.dtype, name
            assert actual.tobytes() == expected.tobytes(), name


def test_reform_shares_its_own_income_tax():
    cases = [(27000, [(age, False, 0)], 0, "LONDON") for age in (15, 16)]
    reform = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026": 0.21}}
    sim = families(2026, cases, reform=reform)
    tax = sim.calculate("income_tax", 2026)
    assert tax[2] > sim.baseline.calculate("income_tax", 2026)[2]
    seen = []

    def check(group):
        if group.simulation is not sim:
            shared = group.simulation.get_array("income_tax", 2026)
            assert shared is not None
            assert shared.tobytes() == tax[2:].tobytes()
            seen.append(group.count)
        return np.zeros(group.count)

    uc_september.september_parts(sim.populations["benunit"], period(2026), check)
    assert seen == [1, 1]


def test_data_keeps_the_annual_childcare_amount():
    import pandas as pd

    from policyengine_uk import Simulation

    frame = pd.DataFrame(
        {
            "person_id": [0, 1],
            "benunit_id": 0,
            "household_id": 0,
            "household_weight": 1.0,
            "region": "LONDON",
            "age": [35, 16],
            "months_since_last_birthday": 6.0,
            "current_education": ["NOT_IN_EDUCATION", "UPPER_SECONDARY"],
            "employment_income": [27000, 0],
            "childcare_expenses": [7500, 0],
            "would_claim_uc": True,
            "uc_has_deduction": False,
        }
    ).add_suffix("__2026")
    sim = Simulation(dataset=frame)
    # Main's whole-year approximation pays 85% of £7,500.
    assert sim.calculate("uc_childcare_element", 2026)[0] == 6375.0000
    assert sim.calculate(uc_september.PERIODS, 2026)[1] == 12
