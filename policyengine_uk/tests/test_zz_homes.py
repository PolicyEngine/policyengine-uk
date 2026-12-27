"""A throwaway look at made-up homes. It ends red on purpose, to print its table."""

import random

import pytest


def draw():
    r = random.Random(3473)
    homes = []
    for i in range(300):
        affected = i % 2 == 0
        year = r.choice([2024, 2025])
        shape = r.choice(["lone", "carer", "couple", "lone", "couple"])
        nation = r.choice(["ENGLAND", "WALES", "SCOTLAND", "SCOTLAND", "ENGLAND"])
        adults = [{} for _ in range(2 if shape == "couple" else 1)]
        first = adults[0]
        first["ca"] = shape != "lone" or r.random() < 0.2
        for a in adults:
            if r.random() < 0.45:
                a["pay"] = round(r.uniform(3, 95), 2)
            elif r.random() < 0.15:
                a["profit"] = round(r.uniform(3, 95), 2)
            if r.random() < 0.25:
                a["pension"] = round(r.uniform(2, 60), 2)
            if a.get("pay") and r.random() < 0.15:
                a["profit"] = -round(r.uniform(3, 40), 2)
            if r.random() < 0.12:
                a[r.choice(["dla_m", "pip_m", "blind"])] = True
            if r.random() < 0.08:
                a["smp"] = (round(r.uniform(60, 184), 2), r.choice([13, 26, 39]))
            elif r.random() < 0.08:
                a["spp"] = (round(r.uniform(60, 184), 2), 2)
        special = ""
        if affected:
            a = r.choice(adults)
            what = r.choice(
                ["iidb", "iidb", "sda", "ma", "wdp", "wdp", "wwp", "two", "wpa+wdp"]
            )
            if a.get("ca") and what in ("sda", "ma", "wpa+wdp"):
                what = r.choice(["iidb", "wdp", "two"])
            if what == "wwp" and a.get("ca") and r.random() < 0.7:
                what = "iidb"
            if what in ("iidb", "two"):
                a["iidb"] = round(r.uniform(10, 170), 2)
            if what == "sda":
                a["sda"] = round(r.uniform(60, 110), 2)
            if what == "ma":
                a["ma"] = (round(r.uniform(27, 184), 2), r.choice([8, 20, 39]))
                a.pop("smp", 0)
                a.pop("spp", 0)
            if what in ("wdp", "two", "wpa+wdp"):
                a["wdp"] = round(r.uniform(5, 150), 2)
                if r.random() < 0.3:
                    a["gip"] = round(r.uniform(5, 60), 2)
                if r.random() < 0.3:
                    a["mob"] = 84.55
            if what == "wwp":
                a["wwp"] = round(r.uniform(20, 150), 2)
                if r.random() < 0.4:
                    a["wwp_supp"] = 119.23
            if what == "wpa+wdp":
                a["wpa"] = round(r.uniform(20, 148), 2)
            if what == "iidb" and not a.get("ca") and r.random() < 0.3:
                a["ib"] = (round(r.uniform(60, 120), 2), r.random() < 0.6)
        else:
            special = r.choice(["", "", "", "", "ni", "child", "old", "wpa"])
            if special == "ni":
                nation = "NORTHERN_IRELAND"
                first["iidb"] = round(r.uniform(10, 90), 2)
            if special == "old" and shape == "couple":
                first["iidb"] = round(r.uniform(10, 90), 2)
            if special == "child" and shape != "lone":
                special = ""
            if special == "wpa" and not first["ca"]:
                first["wpa"] = round(r.uniform(5, 100), 2)
        homes.append(
            dict(
                i=i, affected=affected, year=year, shape=shape, nation=nation,
                adults=adults, special=special, rent=r.random() < 0.5,
            )
        )
    return homes


def situation(home):
    y = home["year"]
    people = {}
    for n, a in enumerate(home["adults"]):
        p = {
            "age": 70 if n == 1 and home["special"] == "old" else 38 + n,
            "is_claimant_or_partner": True,
            "care_hours": 35 if a.get("ca") else 0,
            "would_claim_carers_allowance": bool(a.get("ca")),
            "hours_worked": 520 if a.get("pay") or a.get("profit") else 0,
            "employment_income": a.get("pay", 0) * 52,
            "self_employment_income": a.get("profit", 0) * 52,
            "private_pension_income": a.get("pension", 0) * 52,
            "is_blind": bool(a.get("blind")),
        }
        if n == 0:
            p["income_support_reported"] = 4706
            p["housing_benefit_reported"] = 5200 if home["rent"] else 0
        for key, name in (
            ("iidb", "iidb_reported"), ("sda", "sda"), ("wpa", "widowed_parents_allowance"),
        ):
            if a.get(key):
                p[name] = a[key] * 52
        for key, name, rate in (("dla_m", "dla_m", 28.70), ("pip_m", "pip_m", 28.70)):
            if a.get(key):
                p[name] = rate * 52
        if a.get("smp"):
            p["statutory_maternity_pay"] = a["smp"][0] * a["smp"][1]
        if a.get("spp"):
            p["statutory_paternity_pay"] = a["spp"][0] * a["spp"][1]
        if a.get("ma"):
            p["maternity_allowance_reported"] = a["ma"][0] * a["ma"][1]
            p["maternity_allowance_weeks"] = a["ma"][1]
        if a.get("wdp"):
            p["afcs_reported"] = 52 * (a["wdp"] + a.get("gip", 0) + a.get("mob", 0))
            if a.get("gip"):
                p["afcs_guaranteed_income_payment"] = a["gip"] * 52
            if a.get("mob"):
                p["war_pension_mobility_supplement"] = a["mob"] * 52
        if a.get("wwp"):
            p["war_widows_pension_reported"] = 52 * (a["wwp"] + a.get("wwp_supp", 0))
            if a.get("wwp_supp"):
                p["war_widows_supplementary_pension"] = a["wwp_supp"] * 52
        if a.get("ib"):
            p["incapacity_benefit"] = a["ib"][0] * 52
            p["incapacity_benefit_long_term"] = int(a["ib"][1])
        people[f"adult{n}"] = p
    if home["shape"] == "lone":
        people["child"] = {"age": 3}
        if home["special"] == "child":
            people["child"]["iidb_reported"] = 2_000
    people = {n: {k: {y: v} for k, v in p.items()} for n, p in people.items()}
    house = {"members": list(people), "country": {y: home["nation"]}}
    region = {"ENGLAND": "NORTH_WEST"}.get(home["nation"], home["nation"])
    house["region"] = {y: region}
    if home["rent"]:
        house |= {"rent": {y: 5200}, "tenure_type": {y: "RENT_FROM_COUNCIL"}}
    return {
        "people": people,
        "benunits": {
            "family": {
                "members": list(people),
                "would_claim_IS": {y: True},
                "would_claim_uc": {y: False},
                "would_claim_pc": {y: False},
            }
        },
        "households": {"home": house},
    }


def known(situation, system):
    """Leave out the inputs that the base doesn't have."""
    for p in situation["people"].values():
        for name in [n for n in p if n not in system.variables]:
            del p[name]
    return situation


READ = (
    "income_support", "income_support_applicable_amount",
    "income_support_applicable_income", "housing_benefit",
)


@pytest.mark.parametrize("part", range(4))
def test_homes(part):
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    out = []
    for home in draw()[part::4]:
        sim = Simulation(situation=known(situation(home), system))
        y = home["year"]
        got = [float(sim.calculate(v, y)[0]) for v in READ]
        for v in ("carers_allowance", "carer_support_payment"):
            got.append(float(sim.calculate(v, y).sum()))
        got.append(float(sim.calculate("carers_allowance_supplement", y).sum()))
        out.append(f"{home['i']}:" + ",".join(f"{x:.2f}" for x in got))
    pytest.fail(
        "start\n" + "\n".join("HH " + " ".join(out[k : k + 5]) for k in range(0, len(out), 5)),
        pytrace=False,
    )


LONE = {"age": 35, "income_support_reported": 4706, "housing_benefit_reported": 1}
CA = {**LONE, "care_hours": 35}
NO_CA = {**CA, "would_claim_carers_allowance": False}
BODY = {
    "wdp5000": (LONE, 3, {"afcs_reported": 5000}, {}),
    "iidb5000": (LONE, 3, {"iidb_reported": 5000}, {}),
    "sda": (LONE, 3, {"sda_reported": 1}, {}),
    "iidb_hb": (NO_CA, 0, {"iidb_reported": 7200}, {"rent": 7800}),
    "iidb_hb_pip": (NO_CA, 0, {"iidb_reported": 7200, "pip_m": 1}, {"rent": 7800}),
    "ltib": (LONE, 3, {"iidb": 1000, "incapacity_benefit": 3000,
                       "incapacity_benefit_long_term": 1}, {}),
    "ca_pay_wdp": (CA, 0, {"employment_income": 1040, "afcs": 1040}, {}),
    "ca_wwp42": (CA, 0, {"war_widows_pension": 42.69 * 52}, {}),
    "ca_wwp81": (CA, 0, {"war_widows_pension": 81.90 * 52}, {}),
    "ca_wwp100": (CA, 0, {"war_widows_pension": 100 * 52}, {}),
    "wwp_supp": (LONE, 3, {"war_widows_pension": 161.92 * 52}, {}),
    "mob": (LONE, 3, {"afcs": (94 + 84.55) * 52}, {}),
    "two": (LONE, 3, {"afcs": 1040}, {}),
    "ma56": (LONE, 3, {"pip_m": 1, "maternity_allowance": 56 * 39}, {}),
    "wdp4888": (LONE, 3, {"afcs": 4888}, {}),
    "fire": (CA, 36, {"iidb": 104}, {}),
    "ma2018": (CA, 0, {"pip_m": 1, "maternity_allowance": 145.18 * 10}, {}),
}


def test_body():
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    out = []
    for name, (who, other, extra, home) in BODY.items():
        y = 2018 if name == "ma2018" else 2024
        people = {"adult": {k: {y: v} for k, v in {**who, **extra}.items()}}
        if other:
            people["other"] = {"age": {y: other}}
        if name == "fire":
            people["other"]["employment_income"] = {y: 1040}
        house = {k: {y: v} for k, v in home.items()}
        if home:
            house["tenure_type"] = {y: "RENT_FROM_COUNCIL"}
        claims = {"would_claim_IS": {y: True}, "would_claim_uc": {y: False}}
        claims["would_claim_pc"] = {y: False}
        sit = {
            "people": people,
            "benunits": {"family": {"members": list(people), **claims}},
            "households": {"home": {"members": list(people), **house}},
        }
        sim = Simulation(situation=known(sit, system))
        got = [float(sim.calculate(v, y)[0]) for v in READ]
        got.append(float(sim.calculate("targeted_childcare_entitlement", y).sum()))
        out.append(f"{name}:" + ",".join(f"{x:.2f}" for x in got))
    pytest.fail(
        "start\n" + "\n".join("BB " + " ".join(out[k : k + 4]) for k in range(0, len(out), 4)),
        pytrace=False,
    )
