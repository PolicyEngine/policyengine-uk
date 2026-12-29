import pytest
from policyengine_uk import Simulation


def family(years, teen_age, neighbour=True):
    first = years[0]

    def every(value):
        return {year: value for year in years}

    def aged(age):
        return {year: age + year - first for year in years}

    people = {
        "parent": {"age": aged(40), "employment_income": every(20_000), "person_id": every(1),
                   "person_benunit_id": every(1), "person_household_id": every(1)},
        "teen": {"age": aged(teen_age), "person_id": every(2),
                 "person_benunit_id": every(1), "person_household_id": every(1)},
    }
    benunits = {"b1": {"members": ["parent", "teen"], "benunit_id": every(1)}}
    households = {"h1": {"members": ["parent", "teen"], "region": every("LONDON"),
                         "household_id": every(1), "household_weight": every(1.0)}}
    if neighbour:
        people["nb"] = {"age": aged(22), "current_education": {first: "TERTIARY"}, "person_id": every(3),
                        "person_benunit_id": every(2), "person_household_id": every(2)}
        benunits["b2"] = {"members": ["nb"], "benunit_id": every(2)}
        households["h2"] = {"members": ["nb"], "region": every("LONDON"),
                            "household_id": every(2), "household_weight": every(1.0)}
    return {"people": people, "benunits": benunits, "households": households}


def test_reload():
    out = []
    count = 0
    for years in ((2026,), (2026, 2027), (2026, 2029)):
        for teen_age in (15, 16, 17, 18):
            row = []
            for neighbour in (False, True):
                situation = family(years, teen_age, neighbour)
                direct = Simulation(situation=situation)
                again = Simulation(dataset=Simulation(situation=situation).to_input_dataframe())
                for simulation in (direct, again):
                    row.append([round(float(simulation.calculate("household_net_income", y)[0]), 2) for y in years])
                    count += 1
            out.append(f"MEASURED|{years}|teen {teen_age}|alone {row[0]}|alone reloaded {row[1]}|beside {row[2]}|beside reloaded {row[3]}")
    assert count == 48
    pytest.fail("\n".join(out))
