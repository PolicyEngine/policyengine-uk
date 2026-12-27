"""Throwaway reader table, not for merging."""
import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.system import system

BASE = dict(age=44, car_first_registration_date="2022-05-01", car_fuel_type="PETROL", car_list_price=22000, car_engine_size=1550)
NOCERT = dict(car_has_no_emissions_certificate=True)
DROPPED = set()


def sim(y, homes, country="ENGLAND", scenario=None, entry_year=None):
    people, ben, hh = {}, {}, {}
    for h, members in enumerate(homes):
        names = []
        for i, p in enumerate(members):
            n = f"p{h}_{i}"
            names.append(n)
            q = {}
            for k, v in p.items():
                if k not in system.variables:
                    DROPPED.add(k)
                    continue
                q[k] = v if isinstance(v, dict) else {entry_year or y: v}
            people[n] = q
            ben["b" + n] = {"members": [n]}
        hh[f"h{h}"] = {"members": names, "country": {entry_year or y: country}}
    return Simulation(situation=dict(people=people, benunits=ben, households=hh), scenario=scenario)


def ved(y, homes, *a, var="car_vehicle_excise_duty", **k):
    try:
        return [round(float(x), 2) for x in sim(y, homes, *a, **k).calculate(var, y)]
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:80]}"


def car(**k):
    return {**BASE, **k}


def test_hand():
    R = []
    add = lambda n, v: R.append(f"H {n}: {v}")
    ni = car(pip_m_category="STANDARD", car_is_ved_exempt=False, **NOCERT)
    for a in ("UNKNOWN", "YES", "NO"):
        for v in ("car_vehicle_excise_duty", "household_net_income", "household_tax", "gov_tax"):
            add(f"NI driver {a} {v}", ved(2026, [[dict(ni, car_ved_reduction=a)]], "NORTHERN_IRELAND", var=v))
    for amt in ("pip_m", "pip", "adp_mobility", "adult_disability_payment"):
        for y, c in ((2026, NOCERT), (2023, dict(car_first_registration_date="2023-05-01", car_co2_emissions=256))):
            add(f"amount entered {amt} {y}", ved(y, [[car(**{amt: 1500}, **c)]], "SCOTLAND" if "ad" in amt else "ENGLAND"))
    add("points 8 in 2026", ved(2026, [[car(pip_m_points=8, **NOCERT)]]))
    add("points 8 in 2025 read 2026", ved(2026, [[car(pip_m_points={2025: 8}, **NOCERT)]]))
    add("category 2025 read 2026", ved(2026, [[car(pip_m_category={2025: "STANDARD"}, **NOCERT)]]))
    add("Scotland PIP category", ved(2026, [[car(pip_m_category="STANDARD", **NOCERT)]], "SCOTLAND"))
    add("Scotland ADP 2019/2021/2022 unanswered", [ved(y, [[car(car_first_registration_date="2012-05-01", car_co2_emissions=145, adp_mobility_category="STANDARD")]], "SCOTLAND") for y in (2019, 2021, 2022)])
    add("Scotland ADP 2019/2021/2022 YES", [ved(y, [[car(car_first_registration_date="2012-05-01", car_co2_emissions=145, adp_mobility_category="STANDARD", car_ved_reduction="YES")]], "SCOTLAND") for y in (2019, 2021, 2022)])
    for m in ("ENHANCED", "NONE"):
        add(f"{m} nocert 2026 / first licence 2023", [ved(2026, [[car(pip_m_category=m, **NOCERT)]]), ved(2023, [[car(pip_m_category=m, car_first_registration_date="2023-05-01", car_co2_emissions=256)]])])
    add("Scottish/child DLA higher", ved(2026, [[car(dla_m_category="HIGHER", **NOCERT)]]))
    for y in (2015, 2016, 2018, 2019, 2023, 2024, 2025, 2026, 2027):
        add(f"{y} engine 1549/1550", ved(y, [[car(car_first_registration_date="2000-05-01", car_engine_size=e)] for e in (1549, 1550)]))
        add(f"{y} graduated 2012 at 100,101,111,121,131,141,151,166,176,186,201,226,256", ved(y, [[car(car_first_registration_date="2012-05-01", car_co2_emissions=e)] for e in (100, 101, 111, 121, 131, 141, 151, 166, 176, 186, 201, 226, 256)]))
        add(f"{y} first licence at 1,51,76,91,101,111,131,151,171,191,226,256", ved(y, [[car(car_first_registration_date=f"{y}-05-01", car_co2_emissions=e)] for e in (1, 51, 76, 91, 101, 111, 131, 151, 171, 191, 226, 256)]))
        add(f"{y} at 260: 28feb01,1mar01,22mar06,23mar06,31mar17,1apr17", ved(y, [[car(car_first_registration_date=d, car_co2_emissions=260)] for d in ("2001-02-28", "2001-03-01", "2006-03-22", "2006-03-23", "2017-03-31", "2017-04-01")]))
        add(f"{y} price 40000,40001 age 1,5,6", ved(y, [[car(car_first_registration_date=f"{y-n}-05-01", car_list_price=p, car_co2_emissions=120)] for n in (1, 5, 6) for p in (40000, 40001)]))
        add(f"{y} electric first,1y@30k,1y@40001,1y@50001,1y@1apr", ved(y, [[car(car_fuel_type="ELECTRIC", car_first_registration_date=d, car_list_price=p)] for d, p in ((f"{y}-05-01", 30000), (f"{y-1}-05-01", 30000), (f"{y-1}-05-01", 40001), (f"{y-1}-05-01", 50001), (f"{y-1}-04-01", 50001))]))
        add(f"{y} historic 31dec,1jan", ved(y, [[car(car_first_registration_date=d)] for d in (f"{y-41}-12-31", f"{y-40}-01-01")]))
    old = car(car_first_registration_date="2000-05-01")
    add("two cars 2026 / one / none", [ved(2026, [[old, old]]), ved(2026, [[old, dict(age=40)]]), ved(2026, [[dict(age=40), dict(age=40)]])])
    for y in (2023, 2026):
        add(f"{y} direct entry by partner", ved(y, [[old, dict(age=40, car_vehicle_excise_duty=100)]]))
        add(f"{y} direct entry by other home", ved(y, [[old], [dict(age=40, car_vehicle_excise_duty=100)]]))
        add(f"{y} direct entry in both", ved(y, [[dict(old, car_vehicle_excise_duty=375)], [dict(age=40, car_vehicle_excise_duty=100)]]))
        add(f"{y} household direct entry other home", ved(y, [[old], [dict(age=40)]], var="vehicle_excise_duty"))
    add("nominee elsewhere: keeper home, disabled home", ved(2026, [[car(**NOCERT)], [dict(age=50, pip_m_category="STANDARD")]]))
    add("carry: entries of 2026 read 2027 UNKNOWN/YES/NO", [ved(2027, [[dict(ni, car_ved_reduction=a)]], entry_year=2026) for a in ("UNKNOWN", "YES", "NO")])
    harder = Scenario(parameter_changes={"gov.dwp.pip.mobility.points_thresholds.standard": 10})
    for y, c in ((2026, NOCERT), (2023, dict(car_first_registration_date="2023-05-01", car_co2_emissions=256))):
        for a in ("UNKNOWN", "YES"):
            add(f"{y} points 8, reform needs 10, {a}: base, reform", [ved(y, [[car(pip_m_points=8, car_ved_reduction=a, **c)]], scenario=s) for s in (None, harder)])
    dearer = Scenario(parameter_changes={"gov.dft.vehicle_excise_duty.standard_rate": 300})
    add("reform standard rate 300: std mobility UNKNOWN/YES/NO, none", ved(2026, [[car(pip_m_category="STANDARD", car_co2_emissions=120, car_ved_reduction=a)] for a in ("UNKNOWN", "YES", "NO")] + [[car(car_co2_emissions=120)]], scenario=dearer))
    add("YES cheap: 10,20,35 bands", ved(2026, [[car(car_first_registration_date="2012-05-01", car_co2_emissions=e, car_ved_reduction="YES")] for e in (100, 101, 111)]))
    add("YES electric 2024, 2025, 2026", [ved(y, [[car(car_fuel_type="ELECTRIC", car_first_registration_date="2022-05-01", car_ved_reduction="YES")]]) for y in (2024, 2025, 2026)])
    add("doc: 40000/41000 April 2022 in 2023", ved(2023, [[car(car_first_registration_date="2022-04-10", car_list_price=p, car_co2_emissions=120)] for p in (40000, 41000)]))
    add("diesel non-RDE2 2025,2026 no emissions; 2023", [ved(y, [[car(car_first_registration_date=f"{y}-05-01", car_fuel_type="DIESEL_NON_RDE2")]]) for y in (2025, 2026, 2023)])
    add("desc couple 2019", ved(2019, [[car(car_first_registration_date="2010-05-01", car_co2_emissions=145), car(car_first_registration_date="2017-06-01", car_fuel_type="ELECTRIC", car_list_price=60000)]]))
    add("desc three 2023", ved(2023, [[car(car_first_registration_date="2000-05-01", car_engine_size=1549), car(car_first_registration_date="2023-05-01", car_co2_emissions=170, car_fuel_type="ALTERNATIVE_FUEL"), car(car_first_registration_date="2023-05-01", car_co2_emissions=256)]]))
    T = dict(car_is_qualifying_taxi=True)
    add("desc taxis 2019 electric taxi, not; 2023 alt taxi, not; 2024 alt taxi std UNKNOWN", [ved(2019, [[car(car_first_registration_date="2018-05-01", car_fuel_type="ELECTRIC", car_list_price=60000, **T)], [car(car_first_registration_date="2018-05-01", car_fuel_type="ELECTRIC", car_list_price=60000)]]), ved(2023, [[car(car_co2_emissions=30, car_fuel_type="ALTERNATIVE_FUEL", car_list_price=60000, **T)], [car(car_co2_emissions=30, car_fuel_type="ALTERNATIVE_FUEL", car_list_price=60000)]])])
    small = dict(car_engine_size=1500)
    cases = [(2023, "2023-05-01", 22000, 256), (2023, "2012-05-01", 22000, 256), (2023, "2021-05-01", 60000, 256), (2016, "2016-05-01", 22000, 256), (2026, "2026-05-01", 22000, 256)]
    add("desc certificate table: without, with", [ved(y, [[car(car_first_registration_date=d, car_list_price=p, car_co2_emissions=e, **small, **c)] for c in ({}, NOCERT)]) if True else 0 for y, d, p, e in cases])
    add("limits: 2010@260 2023; EV omitted 60k; caravan 2300 no flag/flag; zero alt 60k omitted/entered", [ved(2023, [[car(car_first_registration_date="2010-05-01", car_co2_emissions=260)]]), ved(2023, [[car(car_first_registration_date="2021-05-01", car_list_price=60000)]]), ved(2023, [[car(car_first_registration_date="2023-05-01", car_co2_emissions=256, car_engine_size=2300, **c)] for c in ({}, NOCERT)]), ved(2023, [[car(car_first_registration_date="2021-05-01", car_list_price=60000, car_fuel_type="ALTERNATIVE_FUEL", **c)] for c in ({}, dict(car_co2_emissions=0))])])
    add("inputs that this commit lacks", sorted(DROPPED))
    pytest.fail("hand\n" + "\n".join(R))
