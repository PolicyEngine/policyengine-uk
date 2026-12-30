"""An unrelated input must not turn a calculated value into an entry."""

import pytest
from policyengine_core.periods import period

from policyengine_uk import Simulation
from policyengine_uk.tests.test_unrelated_household_inputs import (
    neighbour,
    one_adult,
    simulate,
)
from policyengine_uk.utils.supplied_inputs import supplied_rows

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def identified(year, *homes):
    person_id = 0
    for group, home in enumerate(homes, 1):
        for person in home["people"].values():
            person_id += 1
            person.update(
                person_id=person_id, person_benunit_id=group, person_household_id=group
            )
        next(iter(home["benunits"].values()))["benunit_id"] = group
        home["household"].update(household_id=group, household_weight=1)
    return simulate(year, *homes)


def london(age):
    return {
        "people": {
            "parent": {"age": 40, "employment_income": 20_000},
            "child": {"age": age},
        },
        "benunits": {"family": {}},
        "household": {"region": "LONDON"},
    }


@pytest.mark.parametrize("age,year", [(15, 2029), (17, 2027)])
@pytest.mark.parametrize("first", [True, False])
def test_education_after_loading(age, year, first):
    home = london(age)
    home["people"]["child"]["age"] = {2026: age, year: 18}
    home["people"]["parent"]["employment_income"] = {2026: 20_000, year: 20_000}
    other = neighbour(age=22, current_education="TERTIARY")
    alone = identified(2026, home)
    pair = identified(2026, *(home, other) if first else (other, home))
    expected = alone.calculate("household_net_income", year)[0]
    for sim, index in (
        (pair, int(not first)),
        (Simulation(dataset=alone.to_input_dataframe()), 0),
        (Simulation(dataset=pair.to_input_dataframe()), int(not first)),
    ):
        assert sim.calculate("household_net_income", year)[index] == expected


@pytest.mark.parametrize("first", [True, False])
def test_pension_parts(first):
    worker = {
        "people": {
            "worker": {
                "age": 40,
                "hours_worked": 35 * 52,
                "employment_income": 139_127.12,
                "employee_pension_contributions": 65_536.05,
                "personal_pension_contributions": 65_536.05,
                "working_tax_credit_reported": 1,
            }
        },
        "benunits": {"worker_unit": {"would_claim_uc": False}},
        "household": {"region": "LONDON"},
    }
    other = neighbour(pension_contributions=100)
    pair = (worker, other) if first else (other, worker)
    # £8,055.02 after pensions. Round 41% of £100.02 down to £41.00.
    # Daily elements (£6.68 + £2.79) x 365 less £41.00.
    for homes, index in (((worker,), 0), (pair, int(not first))):
        award = simulate(2024, *homes).calculate("working_tax_credit", 2024)
        assert award[index] == pytest.approx(3_415.5500, abs=0.001)


def test_reform_and_group_inputs_after_copy():
    housing = dict(
        region="LONDON", tenure_type="OWNED_OUTRIGHT", council_tax=1_500, rent=0
    )
    original = identified(
        2025,
        one_adult("first", household=housing.copy()),
        neighbour(
            personal_allowance=1_000,
            benunit={"child_benefit": 0},
            household={**housing, "household_benefits": 0},
        ),
        one_adult("last", household=housing.copy()),
    )
    reform = {
        "gov.hmrc.income_tax.allowances.personal_allowance.amount": {
            "2025-01-01.2025-12-31": 10_000
        }
    }
    frame = original.to_input_dataframe()
    loaded = Simulation(dataset=frame, reform=reform)
    for sim in (
        loaded,
        Simulation(dataset=loaded.dataset.copy(), reform=reform),
        Simulation(dataset=original.dataset.copy(), reform=reform),
    ):
        assert sim.calculate("personal_allowance", 2025).tolist() == [
            10_000,
            1_000,
            10_000,
        ]
        for entity, name in (
            ("benunit", "child_benefit"),
            ("household", "household_benefits"),
        ):
            rows = supplied_rows(sim.populations[entity], name, period(2025))
            assert rows.tolist() == [False, True, False]

    frame.attrs.clear()
    plain = Simulation(dataset=frame, reform=reform)
    assert (
        plain.calculate("personal_allowance", 2025).tolist()
        == frame["personal_allowance__2025"].tolist()
    )


def test_different_omissions_each_year():
    original = identified(
        2025,
        one_adult("first", personal_allowance={2025: 0}),
        neighbour(personal_allowance={2026: 0}),
    )
    loaded = Simulation(dataset=original.to_input_dataframe())
    for year, expected in ((2025, [True, False]), (2026, [False, True])):
        rows = supplied_rows(loaded.persons, "personal_allowance", period(year))
        assert rows.tolist() == expected
