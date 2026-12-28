"""Sentences of the description, each worked on made-up homes."""
import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_car_ved_reduction import duty

CAR = dict(car_first_registration_date="2022-05-01", car_fuel_type="PETROL", car_list_price=22000, car_engine_size=1550, car_is_ved_exempt=False, car_has_no_emissions_certificate=True)


def sim(people, region, year, one_home=True, **kw):
    return Simulation(situation={"people": {n: {"age": {str(year): 40}, **p} for n, p in people.items()}, "benunits": {n: {"members": [n]} for n in people}, "households": {"h": {"members": list(people), "region": {str(year): region}}}}, **kw)


def test_claims():
    L = []
    for theirs in (None, "STANDARD", "ENHANCED"):
        for homes in (None, [["a"], ["b"]]):
            row = []
            for letter in "BCE":
                b = {"age": 42} | ({"pip_m_category": theirs} if theirs else {})
                row.append(duty(2026, {"a": CAR | {"age": 44, "pip_m_moving_around": letter}, "b": b}, "NORTHERN_IRELAND", homes)[0])
            L.append(f"duty 4/8/12 points, other {theirs}, {'two homes' if homes else 'same home'}: {row}")
    for theirs in ("STANDARD", "ENHANCED"):
        L.append(f"same home, only the other has {theirs}, driver nothing: {duty(2026, {'a': CAR | {'age': 44}, 'b': {'age': 42, 'pip_m_category': theirs}}, 'NORTHERN_IRELAND')}")
    old = CAR | dict(car_first_registration_date="1960-05-01", car_engine_size=1600, age=44)
    for extra in ({}, {"pip_m_activity_points": 8}, {"pip_m_moving_around": "C"}, {"pip_m_points": 8}, {"pip_m_category": "STANDARD"}, {"pip_m_moving_around": "C", "car_ved_reduction": "YES"}, {"pip_m_moving_around": "C", "car_ved_reduction": "NO"}):
        L.append(f"1960 car 2024 {extra}: {duty(2024, {'a': old | extra}, 'NORTHERN_IRELAND')}")
    a = {"pip_dl_dressing_and_undressing": {"2022": "F"}, "pip_m_category": {"2020": "ENHANCED"}, "pip_m_planning_and_following_journeys": {"2022": "E"}}
    b = {"pip_dl_category": {"2020": "ENHANCED"}, "pip_dl_activity_points": {"2022": 8}, "pip_m_points": {"2020": 11}}
    b2 = {k: v for k, v in b.items() if k != "pip_m_points"} | {"pip_m_activity_points": {"2020": 11}}
    own = {"pip_dl_category": {"2022": "STANDARD"}, "pip_m_category": {"2022": "STANDARD"}}
    old_a = {"pip_m_category": {"2020": "ENHANCED"}}
    old_b = {"pip_dl_category": {"2020": "ENHANCED"}, "pip_m_points": {"2020": 11}}
    for name, x, y in (("entries", a, b), ("2020 points as activity points", a, b2), ("categories", a | {"pip_m_category": {"2020": "ENHANCED", "2022": "STANDARD"}, "pip_dl_category": {"2022": "STANDARD"}}, b | own), ("without new", old_a, old_b)):
        s = sim({"a": x, "b": y}, "WALES", 2022)
        L.append(f"Wales 2022 {name}: {s.calculate('pip', 2022).tolist()} = {s.calculate('pip', 2022).sum():.2f}")
    s = sim({"a": {"pip_dl_preparing_food": {"2025": "E"}, "pip_dl_washing_and_bathing": {"2025": "E"}, "pip_dl_managing_therapy": {"2025": "B"}}}, "LONDON", 2025)
    L.append(f"worked example {s.calculate('pip', 2025).tolist()}")
    # an entry for two years, one by month, beside another person's yearly one
    for key in ("year:2025:2", "2025-06"):
        s = sim({"a": {"pip_dl_preparing_food": {key: "F"}}, "b": {"pip_dl_preparing_food": {"2025": "A"}}}, "LONDON", 2025)
        L.append(f"entered for {key}: " + str({y: [round(float(v), 2) for v in s.calculate('pip_dl', y)] for y in (2024, 2025, 2026, 2027, 2028)}))
    ref = {"gov.dwp.pip.daily_living.descriptor_points.preparing_food.F": {"2025-01-01.2035-12-31": 6}}
    for region in ("LONDON", "SCOTLAND"):
        s = sim({"a": {"pip_dl_preparing_food": {"2026": "F"}}}, region, 2026, reform=ref)
        L.append(f"reform PIP F=6, {region}: pip {s.calculate('pip', 2026)[0]:.2f} adp {s.calculate('adult_disability_payment', 2026)[0]:.2f}")
    s = sim({"a": {"pip_dl_preparing_food": {"2026": "F"}, "pip_dl_category": {"2026": "NONE"}}, "b": {"pip_dl_preparing_food": {"2026": "F"}, "pip_dl_points": {"2026": 0}}, "c": {"pip_m_moving_around": {"2026": "E"}}, "d": {"pip_dl_points": {"2026": 12}}}, "WALES", 2026)
    L.append(f"NONE / 0 / mobility only / total hidden by a's NONE entry: dl {s.calculate('pip_dl', 2026).tolist()} m {s.calculate('pip_m', 2026).tolist()}")
    pytest.fail("\n".join(L), pytrace=False)
