"""Throwaway table for a reading of #3291. Not for merging."""
import hashlib, json, random
import pytest
from policyengine_uk import Simulation

OUT = ["universal_credit", "council_tax_benefit", "scottish_child_payment", "best_start_foods", "housing_benefit",
       "household_benefits", "household_net_income"]
SHARE = "uc_mif_suspended_share"
REGIONS = ["WALES", "SCOTLAND", "NORTHERN_IRELAND", "LONDON", "NORTH_WEST"]
CONF = "uc_is_in_pregnancy_or_post_confinement_period"
N = 100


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


OWN = {2019: 24 / 366, 2020: 1.0, 2021: 117 / 365, 2022: 0.0}
STRICT = {2019: 7 / 366}


def compare(lines, tag, y, d, one, zero, share):
    for o in OUT:
        far = []
        near = lose = moved = 0
        for h in range(N):
            law = share * one[o][h] + (1 - share) * zero[o][h]
            eb, em = abs(d[o][h] - law), abs(zero[o][h] - law)
            moved += d[o][h] != zero[o][h]
            lose += d[o][h] < zero[o][h] - 1
            if eb > em + 2:
                far.append((round((eb - em) / 100, 2), h, REGIONS[h % 5], zero[o][h] / 100, d[o][h] / 100, round(law / 100, 2)))
            near += eb < em - 2
        if moved:
            far.sort(reverse=True)
            lines.append(f"QQ {tag} {y} share {share:.4f} {o}: moved {moved} lose {lose} nearer {near} further {len(far)} regions {sorted(set(x[2] for x in far))}")
            lines += [f"QQ    (extra error, home, region, main, here, by days) {x}" for x in far[:3]]


def test_mix():
    lines = []
    for y in (2019, 2020, 2021, 2022):
        has = SHARE in Simulation(situation=named(*HOMES["wales_single30"], y, None)).tax_benefit_system.variables
        for tag, kw in (("base", {}),) + ((("40p", {"reform": {"gov.dwp.universal_credit.means_test.reduction_rate": {f"{y}-01-01.2100-12-31": 0.4}}}),) if y == 2021 else ()):
            d = table(draw(y, None), y, **kw)
            zero = table(draw(y, 0.0), y, **kw) if has else d
            digest = hashlib.sha256(json.dumps(zero).encode()).hexdigest()[:16]
            lines.append(f"QQ {tag} {y} no-suspension table {digest} sum {sum(zero['household_net_income'])}")
            if has:
                one = table(draw(y, 1.0), y, **kw)
                compare(lines, tag, y, d, one, zero, OWN[y])
                if y in STRICT:
                    compare(lines, tag, y, d, one, zero, STRICT[y])
    pytest.fail("\n".join(lines), pytrace=False)


def test_carry():
    lines = []
    for y in (2018, 2019, 2020, 2021, 2024):
        sit = draw(y, None)
        r = random.Random(y)
        for n, p in sit["people"].items():
            if n.startswith("p") and n.endswith("_0") and r.random() < 0.7:
                p[CONF] = {y: True}
        sim = Simulation(situation=sit)
        for z in range(y, y + 4):
            t = {o: [int(round(float(x) * 100)) for x in sim.calculate(o, z, map_to="household")] for o in OUT}
            lines.append(f"CC entry {y} read {z} {hashlib.sha256(json.dumps(t).encode()).hexdigest()[:12]} uc {sum(t['universal_credit'])/100:.2f} ctb {sum(t['council_tax_benefit'])/100:.2f} net {sum(t['household_net_income'])/100:.2f}")
    pytest.fail("\n".join(lines), pytrace=False)


def test_named2():
    """Welsh homes, by days."""
    rows = []
    homes = {k: v for k, v in HOMES.items() if k.startswith("wales")}
    homes["wales_couple_loss_described"] = ("WALES", [dict(age=30, se=-1000), dict(age=30, emp=10000)], 9600, 1500)
    has = SHARE in Simulation(situation=named(*HOMES["wales_single30"], 2021, None)).tax_benefit_system.variables
    for name, home in homes.items():
        for y in (2019, 2020, 2021):
            for lab, s, flag in (("default", None, None), ("one", 1.0, None), ("zero", 0.0, None), ("flag2018", None, 2018)):
                if s is None or has:
                    t = table(named(*home, y, s, flag), y)
                    rows.append(f"RR {name} {y} {lab} " + " ".join(f"{t[o][0]/100:.2f}" for o in OUT))
    pytest.fail("\n".join(rows), pytrace=False)


@pytest.mark.skipif(True, reason="done")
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
