"""Throwaway reader's test: exports and copies. Made-up households only."""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.data import Dataset

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.system import system

P = "school_travel_"
HERE = P + "eligibility_status" in system.variables
FACTS = {
    "assessment_date": pd.Timestamp("2026-06-15"),
    "verified_date_of_birth": pd.Timestamp("2014-01-15"),
    "assessment_territory": "ENGLAND",
    "assessment_context": "REGISTERED_SINGLE_NEW_ASSESSMENT",
    "compulsory_school_age": "YES",
    "qualifying_school": "YES",
    "nearer_school_arrangements": "YES",
    "suitable_boarding_arrangements": "NO",
    "walking_distance": 2.5,
    "road_distance": 5.0,
    "nearer_suitable_school_count": 2.0,
    "mobility_assessment": "ABLE_TO_WALK",
    "route_safety": "SAFE_ACCOMPANIED_ROUTE",
    "financial_basis": "TARGETED_FSM_512ZB4",
    "religion_or_belief_preference": "NO",
    "nearer_suitable_belief_school": "NO",
}
GROUPS = {
    "none": [],
    "choice": ["financial_basis"],
    "date": ["assessment_date"],
    "number": ["walking_distance"],
    "all": list(FACTS),
}


def table(names):
    person = {
        "person_id": [1, 2],
        "person_benunit_id": [1, 1],
        "person_household_id": [1, 1],
        "age": [12, 40],
        "gender": ["MALE", "FEMALE"],
        "employment_income": [0.0, 30_000.0],
    }
    person |= {P + k: [FACTS[k]] * 2 for k in names}
    return UKSingleYearDataset(
        person=pd.DataFrame(person),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [2.0],
                "region": ["LONDON"],
                "tenure_type": ["RENT_PRIVATELY"],
                "rent": [9000.0],
                "council_tax": [1500.0],
            }
        ),
        fiscal_year=2026,
    )


def situation(names):
    facts = {P + k: {2026: str(v.date()) if hasattr(v, "date") else v} for k, v in FACTS.items() if k in names}
    return {
        "people": {"c": {"age": {2026: 12}} | facts, "a": {"age": {2026: 40}, "employment_income": {2026: 30_000}} | facts},
        "benunits": {"b": {"members": ["c", "a"]}},
        "households": {"h": {"members": ["c", "a"], "region": {2026: "LONDON"}}},
    }


class Core(Dataset):
    def __init__(self, dataset):
        self.arrays = {
            name: {dataset.time_period: column.to_numpy()}
            for t in dataset.tables
            for name, column in t.items()
        }

    def load_dataset(self):
        return self.arrays


def export(sim):
    return UKSingleYearDataset.from_simulation(sim, fiscal_year=2026)


def saved(dataset, tmp_path):
    dataset.save(tmp_path / "made-up.h5")
    return UKSingleYearDataset(tmp_path / "made-up.h5")


def routes(names, tmp):
    M, S = Microsimulation, Simulation
    d = lambda: table(names)
    cut = {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2026-01-01.2026-12-31": 10_000}}
    return {
        "M(table)": lambda: M(dataset=d()),
        "M(export M)": lambda: M(dataset=export(M(dataset=d()))),
        "S(export M)": lambda: S(dataset=export(M(dataset=d()))),
        "M(saved export M)": lambda: M(dataset=saved(export(M(dataset=d())), tmp)),
        "M(multi export M)": lambda: M(dataset=UKMultiYearDataset(datasets=[export(M(dataset=d()))])),
        "M(export S)": lambda: M(dataset=export(S(dataset=d()))),
        "M(home)": lambda: M(situation=situation(names)),
        "M(export M(home))": lambda: M(dataset=export(M(situation=situation(names)))),
        "M(core)": lambda: M(dataset=Core(d())),
        "S(core)": lambda: S(dataset=Core(d())),
        "M(frame of M)": lambda: M(dataset=M(dataset=d()).to_input_dataframe()),
        "M clone": lambda: M(dataset=d()).clone(),
        "M subsample": lambda: M(dataset=d()).subsample(n=5, seed=1, time_period=2026),
        "M reform": lambda: M(dataset=d(), reform=cut),
        "M reform baseline": lambda: M(dataset=d(), reform=cut).baseline,
        "M(home) reform": lambda: M(situation=situation(names), reform=cut),
    }


@pytest.mark.parametrize("group", list(GROUPS) if HERE else ["none"])
def test_routes(group, tmp_path):
    out = []
    for label, make in routes(GROUPS[group], tmp_path).items():
        try:
            sim = make()
            got = f"{float(np.sum(np.asarray(sim.calculate('household_net_income', 2026)))):.2f}"
            if HERE:
                got += "/" + str(np.asarray(sim.calculate(P + "eligibility_status", 2026))[0])[:9]
        except Exception as e:
            got = f"{type(e).__name__}: {str(e)[:110]}"
        out.append(f"E  RT {group} {label} = {got}")
    pytest.fail("\n".join(out), pytrace=False)


def test_put_back():
    names = ["region", "gender", "employment_income", "tenure_type"]
    if HERE:
        names += [P + k for k in FACTS]
    out = []
    for kind, make in (("M", Microsimulation), ("S", Simulation)):
        for name in names:
            sim = make(dataset=table(list(FACTS) if HERE else []))
            try:
                value = sim.calculate(name, 2026)
                sim.set_input(name, 2026, value)
                same = np.array_equal(np.asarray(sim.calculate(name, 2026)), np.asarray(value))
                got = f"ok same={same}"
            except Exception as e:
                got = f"{type(e).__name__}: {str(e)[:90]}"
            out.append(f"E  PUT {kind} {name} {got}")
    pytest.fail("\n".join(out), pytrace=False)
