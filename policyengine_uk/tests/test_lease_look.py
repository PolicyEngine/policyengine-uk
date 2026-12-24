"""A throwaway look at a few households. Each test fails with its figures."""

import numpy as np

from policyengine_uk import Simulation

V = "new_non_residential_lease_rent_net_present_value"
R = V + "_reported"
T = "new_non_residential_lease_term"
HV = "new_residential_lease_rent_net_present_value"


def sit(*homes):
    return {
        "people": {f"p{i}": {"age": {2026: 40}} for i in range(len(homes))},
        "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(len(homes))},
        "households": {
            f"h{i}": {"members": [f"p{i}"], "region": {2014: "LONDON"}, **h}
            for i, h in enumerate(homes)
        },
    }


def show(sim, *names, years=(2026, 2027)):
    return {
        f"{n[:9]}{'R' if n.endswith('reported') else ''} {y}": [
            round(float(x), 2) for x in sim.calculate(n, y)
        ]
        for n in names
        for y in years
    }


def out(x):
    raise AssertionError(str(x).replace("\n", " "))


SHOP = {"non_residential_rent": {2026: 40_000}, T: {2026: 10}}


def test_a_report_mixed():
    out(show(Simulation(situation=sit(SHOP, {**SHOP, R: {2026: 400_000}})), V, "stamp_duty_land_tax"))


def test_b_home_mixed():
    home = {"rent": {2026: 24_000}, "new_residential_lease_term": {2026: 10}}
    out(show(Simulation(situation=sit(home, {**home, HV + "_reported": {2026: 400_000}})), HV, "stamp_duty_land_tax"))


def test_c_different_years():
    a = {**SHOP, R: {2026: 400_000}}
    b = {"non_residential_rent": {2026: 40_000}, T: {2027: 10}, R: {2028: 300_000}}
    out(show(Simulation(situation=sit(a, b, SHOP)), V, R, "stamp_duty_land_tax", years=(2028, 2027, 2026, 2029)))


def test_d_set_after():
    sim = Simulation(situation=sit(SHOP, SHOP))
    x = show(sim, V, "stamp_duty_land_tax")
    sim.set_input(R, 2026, np.array([-1, 0.0]))
    y = show(sim, V, "stamp_duty_land_tax")
    z = show(sim.clone(), "stamp_duty_land_tax")
    b = show(sim.get_branch("q"), "stamp_duty_land_tax")
    out((x, y, z, b))


def test_e_edges():
    e = [
        {R: {2026: 150_000}},
        {R: {2026: 150_100}},
        {"non_residential_rent": {2026: -40_000}, T: {2026: 10}},
        {"non_residential_rent": {2026: 40_000}, T: {2026: -3}},
        {R: {2026: -5}, **SHOP},
        {"non_residential_rent": {2026: 0}, T: {2026: 10}},
    ]
    out(show(Simulation(situation=sit(*e)), V, "stamp_duty_land_tax", years=(2026,)))


def test_f_nations():
    hs = [
        {"region": {2014: r}, R: {2026: 2_500_000}, HV + "_reported": {2026: 325_000}}
        for r in ["LONDON", "NORTHERN_IRELAND", "SCOTLAND", "WALES"]
    ]
    out(show(Simulation(situation=sit(*hs)), "stamp_duty_land_tax", "land_and_buildings_transaction_tax", "land_transaction_tax", years=(2026,)))


def test_g_wales_2017():
    hs = [{"region": {2014: "WALES"}, "rent": {2017: 200_000}}, {"region": {2014: "WALES"}, HV + "_reported": {2017: 200_000}}]
    out(show(Simulation(situation=sit(*hs)), "stamp_duty_land_tax", "land_transaction_tax", years=(2017, 2018)))


def test_h_reform():
    sim = Simulation(situation=sit(SHOP, {**SHOP, R: {2026: 400_000}}), reform={"gov.lease_rent_discount_rate": 0.05})
    out((show(sim, V, "stamp_duty_land_tax"), show(sim.baseline, V, "stamp_duty_land_tax")))


def test_i_export():
    sim = Simulation(situation=sit(SHOP, {**SHOP, R: {2026: 400_000}}))
    sim.calculate("household_net_income", 2026)
    frame = sim.to_input_dataframe()
    out({c: frame[c].tolist() for c in frame.columns if "lease" in c})


def test_j_part_year():
    hs = [
        {"non_residential_rent": {2026: 200_000}, T: {2026: 0.5}},
        {"non_residential_rent": {2026: 200_000}, R: {2026: 193_236.72}},
        {"non_residential_rent": {2026: 400_000}, T: {2026: 0.5}},
        {"non_residential_rent": {2026: 200_000}, T: {2026: 0.5}, R: {2026: 193_236.72}},
    ]
    out(show(Simulation(situation=sit(*hs)), V, "stamp_duty_land_tax"))
