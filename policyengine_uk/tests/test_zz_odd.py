import numpy as np
import pytest
from policyengine_uk import Simulation

Y = 2026


def situation(first, second, when=Y, **extra):
    people = {n: {"age": {Y: a}} for n, a in zip("abcd", (50, 29, 50, 29))}
    home = {"region": {Y: "NORTH_EAST"}, "tenure_type": {Y: "RENT_FROM_COUNCIL"}, "rent": {Y: 15_000}}
    return {
        "people": people,
        "benunits": {"x": {"members": ["a", "b"], **{k: {when: v} for k, v in first.items()}}, "y": {"members": ["c", "d"], **{k: {Y: v} for k, v in second.items()}}},
        "households": {"h": {"members": ["a", "b"], **home}, "i": {"members": ["c", "d"], **home}},
        **extra,
    }


PAIRS = [({"is_married": True}, {"is_couple": True}), ({"is_married": True}, {"relation_type": "COUPLE"}), ({"is_couple": True}, {"relation_type": "COUPLE"})]


@pytest.mark.parametrize("first,second", PAIRS)
def test_reform_clone_and_dataset(first, second):
    s = situation(first, second)
    for sim in (
        Simulation(situation=s),
        Simulation(situation=s).clone(),
        Simulation(situation=s, reform={"gov.hmrc.child_benefit.amount.eldest": {"2026": 30}}),
        Simulation(dataset=Simulation(situation=s).dataset),
    ):
        assert list(sim.calculate("is_couple", Y)) == [True, True]
        assert sim.calculate("universal_credit", Y) == pytest.approx([22_020, 22_020], abs=0.01)


def test_axes():
    axes = [[{"name": "employment_income", "min": 0, "max": 4_000, "count": 3, "period": Y}]]
    sim = Simulation(situation=situation(*PAIRS[0], axes=axes))
    assert sim.calculate("is_couple", Y).all()
    assert len(sim.calculate("is_couple", Y)) == 6


def test_twelve_months_entry():
    sim = Simulation(situation=situation({"is_married": True}, {"is_couple": True}, when=f"month:{Y}-01:12"))
    print(sim.calculate("is_couple", Y), sim.calculate("universal_credit", Y))


def test_entry_in_two_years():
    s = situation({}, {})
    s["benunits"]["x"]["is_married"] = {2025: True, 2026: True}
    s["benunits"]["y"]["is_couple"] = {2025: True, 2026: True}
    sim = Simulation(situation=s)
    for y in (2025, 2026):
        assert sim.calculate("is_couple", y).all(), y


def test_neutralized():
    from policyengine_core.reforms import Reform

    class neutral(Reform):
        def apply(self):
            self.neutralize_variable("is_married")

    sim = Simulation(situation=situation({"is_married": True}, {"is_couple": True}), reform=neutral)
    print("NEUTRAL", sim.calculate("is_claimant_or_partner", Y), sim.calculate("is_couple", Y))


def test_data_frame_with_one_family_married():
    import pandas as pd

    sim = Simulation(situation=situation({"is_married": True}, {"is_married": False}))
    assert list(sim.calculate("is_couple", Y)) == [True, False]
