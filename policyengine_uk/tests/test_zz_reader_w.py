"""Throwaway table for a reading of #3291. Not for merging."""
import base64, json, lzma, random
import pytest
from policyengine_uk import Simulation

OUT = ["universal_credit", "council_tax_benefit", "scottish_child_payment", "best_start_foods", "housing_benefit",
       "household_benefits", "household_net_income"]
SHARE = "uc_mif_suspended_share"
REGIONS = ["WALES", "SCOTLAND", "NORTHERN_IRELAND", "LONDON", "NORTH_WEST"]
CONF = "uc_is_in_pregnancy_or_post_confinement_period"
N = 200


def draw(y, share, reform_seed=0):
    r = random.Random(991 + y)
    people, units, homes = {}, {}, {}
    for h in range(N):
        members = []
        for f in range(r.choice([1, 1, 1, 1, 2])):
            mine = []
            for a in range(r.choice([1, 1, 2])):
                n = f"p{h}_{f}_{a}"
                kind = "se" if a == 0 and f == 0 else r.choice(["se", "emp", "none", "none"])
                people[n] = {"age": {y: r.choice([19, 22, 24, 25, 30, 40, 55, 64])},
                             "self_employment_income": {y: r.choice([-1000, 0.01, 2000, 4000, 7000, 10000, 14000]) if kind == "se" else 0},
                             "employment_income": {y: r.choice([5000, 10000, 16000]) if kind == "emp" else 0},
                             "hours_worked": {y: 1820 if kind != "none" else 0},
                             CONF: {y: a == 0 and r.random() < 0.05}}
                if kind == "se":
                    people[n]["employment_status"] = {y: "FT_SELF_EMPLOYED"}
                mine.append(n)
            for c in range(r.choice([0, 0, 1, 2])):
                n = f"c{h}_{f}_{c}"
                people[n] = {"age": {y: r.choice([1, 3, 5, 9, 14])}}
                mine.append(n)
            for n in mine:
                people[n]["is_benunit_head"] = {y: n == mine[0]}
                if share is not None:
                    people[n][SHARE] = {y: share}
            units[f"b{h}_{f}"] = {"members": mine, "would_claim_uc": {y: True}}
            members += mine
        homes[f"h{h}"] = {"members": members, "region": {y: REGIONS[h % 5]}, "council_tax": {y: r.choice([1000, 1500, 2000])},
                          "rent": {y: r.choice([0, 6000, 6000, 9600])}}
        for n in members:
            people[n].pop("is_benunit_head")
    return {"people": people, "benunits": units, "households": homes}


def table(sit, y, **kw):
    sim = Simulation(situation=sit, **kw)
    return {o: [int(round(float(x) * 100)) for x in sim.calculate(o, y, map_to="household")] for o in OUT}


@pytest.mark.parametrize("y", [2019, 2020, 2021, 2022])
def test_mix(y):
    out = {}
    has = SHARE in Simulation(situation=draw(y, None)).tax_benefit_system.variables
    for k, s in (("d", None), ("one", 1.0), ("zero", 0.0)):
        if s is None or has:
            out[k] = table(draw(y, s), y)
    if y == 2021:
        reform = {"gov.dwp.universal_credit.means_test.reduction_rate": {f"{y}-01-01.2100-12-31": 0.4}}
        for k, s in (("rd", None), ("rone", 1.0), ("rzero", 0.0)):
            if s is None or has:
                out[k] = table(draw(y, s), y, reform=reform)
    text = base64.b85encode(lzma.compress(json.dumps(out, separators=(",", ":")).encode(), preset=9)).decode()
    pytest.fail("\n".join(f"ZZ{y}{i:03d}~{text[j:j+370]}" for i, j in enumerate(range(0, len(text), 370))), pytrace=False)


HOMES = {
    # name: (region, [people], rent, council tax)
    "wales_single30": ("WALES", [dict(age=30, se=4000)], 6000, 1500),
    "wales_couple_loss": ("WALES", [dict(age=30, se=-1000), dict(age=30, emp=10000)], 9600, 1500),
    "wales_single40_7k": ("WALES", [dict(age=40, se=7000)], 6000, 1500),
    "scot_lone_child3": ("SCOTLAND", [dict(age=30, se=4000), dict(age=3)], 6000, 1500),
    "scot_couple_child3": ("SCOTLAND", [dict(age=30, se=4000), dict(age=30, emp=16000), dict(age=3)], 6000, 1500),
    "scot_couple_child3_r9600": ("SCOTLAND", [dict(age=30, se=4000), dict(age=30, emp=16000), dict(age=3)], 9600, 1500),
    "england_single30": ("NORTH_WEST", [dict(age=30, se=4000)], 6000, 1500),
    "ni_single30": ("NORTHERN_IRELAND", [dict(age=30, se=4000)], 6000, 1500),
}


def named(region, folk, rent, ct, y, share, flag=None):
    people = {}
    for i, p in enumerate(folk):
        q = {"age": {y: p["age"]}}
        if "se" in p:
            q.update(self_employment_income={y: p["se"]}, hours_worked={y: 1900}, employment_status={y: "FT_SELF_EMPLOYED"})
            if flag is not None:
                q[CONF] = {flag: True}
        if "emp" in p:
            q.update(employment_income={y: p["emp"]}, hours_worked={y: 1820})
        if share is not None:
            q[SHARE] = {y: share}
        people[f"p{i}"] = q
    m = list(people)
    return {"people": people, "benunits": {"b": {"members": m, "would_claim_uc": {y: True}}},
            "households": {"h": {"members": m, "region": {y: region}, "rent": {y: rent}, "council_tax": {y: ct}}}}


def test_named():
    has = SHARE in Simulation(situation=named(*HOMES["wales_single30"], 2021, None)).tax_benefit_system.variables
    rows = []
    for name, home in HOMES.items():
        for y in (2019, 2020, 2021):
            for lab, s, flag in (("default", None, None), ("one", 1.0, None), ("zero", 0.0, None), ("flag2018", None, 2018), ("flag2018zero", 0.0, 2018)):
                if s is not None and not has:
                    continue
                t = table(named(*home, y, s, flag), y)
                rows.append(f"NN {name} {y} {lab} " + " ".join(f"{t[o][0]/100:.2f}" for o in OUT))
    pytest.fail("\n".join(rows), pytrace=False)
