"""Throwaway table, not for merging."""
import pytest
from policyengine_uk import CountryTaxBenefitSystem, Scenario, Simulation

VARS = CountryTaxBenefitSystem().variables


def one(year, country="ENGLAND", scenario=None, **inputs):
    y = str(year)
    return Simulation(
        scenario=scenario,
        situation={
            "people": {"a": {k: {y: v} for k, v in inputs.items() if k in VARS}},
            "benunits": {"b": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "country": {y: country}}},
        },
    )


def carers():
    rows = []

    def show(name, year, country="ENGLAND", **x):
        s = one(year, country, age=45, care_hours=40, **x)
        g = lambda v: float(s.calculate(v, year)[0]) if v in VARS else float("nan")
        e = g("carers_allowance_earnings")
        rows.append(
            f"{name} | {year} {country} | earn {e:.4f} wk {e/52:.4f} | CA {g('carers_allowance'):.2f} | CSP {g('carer_support_payment'):.2f} | NI {g('ni_class_1_employee'):.2f}"
        )

    ni0 = dict(ni_class_1_employee=0)
    for nation in ("ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"):
        two19 = dict(employment_income=11300.40, employee_pension_contributions=9166.72)
        two20 = dict(employment_income=12230.60, employee_pension_contributions=10496.33)
        show("two jobs, none", 2019, nation, **two19)
        show("two jobs, 0", 2019, nation, **two19, **ni0)
        show("two jobs, none", 2020, nation, **two20)
        show("two jobs, 0", 2020, nation, **two20, **ni0)
    show("director example", 2022, employment_income=12258, personal_pension_contributions=10697.86, is_full_year_category_a_director=True)
    emp = dict(employment_income=1121.94 * 12, employee_pension_contributions=463.88 * 12)
    show("employee 1121.94", 2026, **emp)
    show("employee 1121.94", 2026, "SCOTLAND", **emp)
    big = dict(employment_income=13440, employee_pension_contributions=5524.56)
    for nation in ("ENGLAND", "SCOTLAND"):
        show("13440 none", 2026, nation, **big)
        show("13440 director", 2026, nation, **big, is_full_year_category_a_director=True)
        show("13440 NI 69.60", 2026, nation, **big, ni_class_1_employee=69.60)
        show("13440 NI 140.16", 2026, nation, **big, ni_class_1_employee=140.16)
    show("weekly 2015 none", 2015, employment_income=180.06 * 52, employee_pension_contributions=6973.20)
    show("weekly 2015 156.52", 2015, employment_income=180.06 * 52, employee_pension_contributions=6973.20, ni_class_1_employee=156.52)
    show("weekly 2017 none", 2017, employment_income=9360, employee_pension_contributions=6367.92)
    show("weekly 2017 143.52", 2017, employment_income=9360, employee_pension_contributions=6367.92, ni_class_1_employee=143.52)
    for nation in ("ENGLAND", "NORTHERN_IRELAND"):
        show("care charges 2000", 2026, nation, employment_income=12000, carers_allowance_care_charges=2000)
    # Two families in a home, #3350
    y = "2026"
    p = lambda **x: {k: {y: v} for k, v in dict(age=45, care_hours=40, is_full_year_category_a_director=True, **big, **x).items()}
    s = Simulation(situation={
        "people": {"a": p(ni_class_1_employee=69.60), "b": p()},
        "benunits": {"x": {"members": ["a"]}, "y": {"members": ["b"]}},
        "households": {"h": {"members": ["a", "b"]}},
    })
    rows.append(f"#3350 NI {s.calculate('ni_class_1_employee', 2026)} CA {s.calculate('carers_allowance', 2026)}")
    return rows


CAR = "car_vehicle_excise_duty"


def duty():
    rows = []

    def show(name, year, want, scenario=None, **x):
        gone = [k for k in x if k not in VARS]
        try:
            v = float(one(year, scenario=scenario, age=40, **x).calculate(CAR, year)[0])
        except Exception as e:
            v = f"{type(e).__name__}: {e}"[:120]
        flag = "" if isinstance(v, float) and abs(v - want) < 0.01 else "  <> LAW"
        rows.append(f"{name} | {year} | {v} | law {want}{flag}{' | no input ' + ','.join(gone) if gone else ''}")

    d = "car_first_registration_date"
    c, e, f, pr = "car_co2_emissions", "car_engine_size", "car_fuel_type", "car_list_price"
    no, taxi, ex = "car_has_no_emissions_certificate", "car_is_qualifying_taxi", "car_is_ved_exempt"
    old = {d: "2010-05-01", c: 260}
    show("2010 car on road", 2023, 695, **old)
    show("2010 car off road, date in", 2023, 0, **old)
    show("2010 car off road, date out", 2023, 0, **{c: 260})
    show("2010 sold, no entry", 2023, 57.92, **old)
    show("2010 sold, duty entered", 2023, 57.92, **old, **{CAR: 57.92})
    ev = {d: "2022-05-01", pr: 60000}
    show("EV 60k, fuel+CO2 out", 2023, 0, **ev)
    show("EV 60k, ELECTRIC", 2023, 0, **ev, **{f: "ELECTRIC"})
    show("alt ZE 60k, CO2 out", 2023, 0, **ev, **{f: "ALTERNATIVE_FUEL"})
    show("alt ZE 60k, CO2 0", 2023, 0, **ev, **{f: "ALTERNATIVE_FUEL", c: 0})
    show("alt taxi 60k no entry", 2023, 170, **ev, **{f: "ALTERNATIVE_FUEL"})
    show("alt taxi 60k entry", 2023, 170, **ev, **{f: "ALTERNATIVE_FUEL", taxi: True})
    # Motor caravans, 256 g/km, 2,300 cc
    first = {2019: 2135, 2020: 2175, 2021: 2245, 2022: 2365, 2023: 2605, 2024: 2745, 2025: 5490, 2026: 5690}
    flat = {2020: 150, 2021: 155, 2022: 165, 2023: 180, 2024: 190, 2025: 195, 2026: 200}
    high = {2020: 475, 2021: 490, 2022: 520, 2023: 570, 2024: 600, 2025: 195, 2026: 200}
    general = {2019: 265, 2020: 270, 2021: 280, 2022: 295, 2023: 325, 2024: 345, 2025: 360, 2026: 375}
    van = {c: 256, e: 2300}
    for y in range(2019, 2027):
        for price in (39000, 60000):
            want = first[2019] if y == 2019 else (high if price > 40000 else flat)[y]
            show(f"caravan 11 Mar 2020 {price} false", y, want, **van, **{d: "2020-03-11", pr: price})
            show(f"caravan 12 Mar 2020 {price} true", y, general[y], **van, **{d: "2020-03-12", pr: price, no: True})
        show("caravan 12 Mar 2020 60000 not entered", y, general[y], **van, **{d: "2020-03-12", pr: 60000})
        show("caravan new this year, true", y, general[y], **van, **{d: f"{y + 1}-03-20", pr: 60000, no: True})
        show("caravan new this year, not entered", y, general[y], **van, **{d: f"{y + 1}-03-20", pr: 60000})
    show("caravan 2010, 260 g/km false", 2023, 695, **{d: "2010-05-01", c: 260, e: 2300})
    show("caravan 1 Jun 2018 new false", 2018, 2070, **van, **{d: "2018-06-01"})
    show("caravan 2018 no figure, true", 2023, 325, **{d: "2018-06-01", e: 2300, no: True})
    # Description amounts
    unc = {e: 1500, c: 256}
    for y, day, a, b in ((2023, "2023-05-01", 2605, 200), (2016, "2016-05-01", 1120, 145), (2026, "2026-05-01", 5690, 230)):
        show("no certificate, new, not entered", y, b, **unc, **{d: day})
        show("no certificate, new, entered", y, b, **unc, **{d: day, no: True})
    show("no cert graduated renewal, not", 2023, 200, **unc, **{d: "2010-05-01"})
    show("no cert graduated renewal, entered", 2023, 200, **unc, **{d: "2010-05-01", no: True})
    show("no cert expensive renewal, not", 2023, 200, **unc, **{d: "2022-05-01", pr: 60000})
    show("no cert expensive renewal, entered", 2023, 200, **unc, **{d: "2022-05-01", pr: 60000, no: True})
    show("no cert 1550cc CO2 out, not", 2023, 325, **{d: "2023-05-01", e: 1550})
    show("no cert 1550cc CO2 out, entered", 2023, 325, **{d: "2023-05-01", e: 1550, no: True})
    for y, a in ((2025, 130), (2026, 135), (2027, 140), (2028, 140)):
        show("diesel non-RDE2 CO2 0", y, a, **{d: f"{y}-05-01", f: "DIESEL_NON_RDE2", c: 0})
        show("diesel non-RDE2 CO2 out", y, a, **{d: f"{y}-05-01", f: "DIESEL_NON_RDE2"})
    t = {d: "2019-03-05", pr: 50001, f: "ELECTRIC"}
    show("EV taxi 2019", 2019, 145, **t, **{taxi: True})
    show("EV not taxi 2019", 2019, 320, **t)
    show("EV 40000 2019", 2019, 0, **{**t, pr: 40000})
    show("EV 2020", 2020, 0, **t)
    show("petrol 145 g", 2019, 160, **{d: "2010-05-01", c: 145})
    show("EV 2017 60k", 2019, 320, **{d: "2017-06-01", pr: 60000, f: "ELECTRIC"})
    show("2000 car 1549cc", 2023, 200, **{d: "2000-05-01", e: 1549})
    show("alt new 170", 2023, 635, **{d: "2023-05-01", f: "ALTERNATIVE_FUEL", c: 170})
    show("1960 car", 2023, 0, **{d: "1960-05-01", e: 2000})
    show("PIP exempt not entered", 2023, 0, **{d: "2023-05-01", c: 256})
    show("PIP exempt entered", 2023, 0, **{d: "2023-05-01", c: 256, ex: True})
    # Cutoff reform
    for years, day_in, day_out in ((25, "1997-12-31", "1998-01-01"), (25.0, "1997-12-31", "1998-01-01"), (40, "1982-12-31", "1983-01-01"), (40.0, "1982-12-31", "1983-01-01")):
        try:
            sc = Scenario(parameter_changes={"gov.dft.vehicle_excise_duty.historic_vehicle_cutoff": {"2023": years}})
            show(f"cutoff {years!r} before", 2023, 0, sc, **{d: day_in, e: 2000})
            show(f"cutoff {years!r} on", 2023, 325, sc, **{d: day_out, e: 2000})
        except Exception as x:
            rows.append(f"cutoff {years!r}: {type(x).__name__} {x}"[:160])
    # 3350
    y = "2026"
    s = Simulation(situation={
        "people": {"a": {"age": {y: 40}, d: {y: "2000-05-01"}, e: {y: 2000}}, "b": {"age": {y: 40}, CAR: {y: 100}}},
        "benunits": {"x": {"members": ["a"]}, "y": {"members": ["b"]}},
        "households": {"h": {"members": ["a"]}, "i": {"members": ["b"]}},
    })
    rows.append(f"#3350 {s.calculate(CAR, 2026)}")
    return rows


def pack(rows):
    lines = [""]
    for r in rows:
        if len(lines[-1]) + len(r) > 370:
            lines.append("")
        lines[-1] += " ## " + r
    return "\n".join(lines)


@pytest.mark.parametrize("part", ["carers", "duty"])
def test_table(part):
    if part == "carers":
        pytest.fail(pack(carers()))
    rows = duty()
    off = [r for r in rows if "<> LAW" in r or "#3350" in r or "cutoff" in r]
    pytest.fail(f"{len(rows)} rows\nNOT LAW\n{pack(off)}\nLAW\n{pack([r for r in rows if r not in off])}")
