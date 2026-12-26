"""Throwaway reading test: prints a packed table, never for merging."""

import base64, hashlib, json, multiprocessing as mp, random, time, warnings, zlib

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_claimant_rent import property_system
from unittest.mock import patch

DED, HB, ELIG = (
    "housing_benefit_non_dep_deductions",
    "housing_benefit",
    "housing_benefit_eligible_rent",
)
OTHER = ("universal_credit", "council_tax_benefit", "household_net_income")
CHARGE = "household_benefits_individual_non_dep_deduction"


def build(situation, reform=None):
    with patch(
        "policyengine_uk.simulation.CountryTaxBenefitSystem",
        side_effect=property_system().clone,
    ):
        return Simulation(situation=situation, reform=reform)


def pence(sim, name, year):
    return [int(round(float(v) * 100)) for v in sim.calculate(name, year)]


# ---------------------------------------------------------------- drawn homes
REGIONS = ["LONDON", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
LIMITS = [0, 0, 120, 192, 191.99, 279, 365, 485, 605, 700, 129, 189, 246]


def draw(i):
    r = random.Random(f"c4-{i}")
    year = 2015 + i % 16
    n = r.choice([2, 2, 2, 3, 3, 4])
    bill = r.choice([1200000, 520000, 780000, r.randrange(300000, 1500000)])
    mode = r.choices(
        ["complete", "missing", "short", "over", "personal", "none"],
        [70, 7, 7, 5, 6, 5],
    )[0]
    cuts = sorted(r.randrange(0, bill + 1) for _ in range(n - 1))
    direct = [b - a for a, b in zip([0, *cuts], [*cuts, bill])]
    if r.random() < 0.25:  # somebody pays nothing towards the bill
        k = r.randrange(1, n)
        direct[0] += direct[k]
        direct[k] = 0
    if r.random() < 0.12:  # the head pays the whole bill
        direct = [bill] + [0] * (n - 1)
    lodging = [0] * n
    for k in range(1, n):
        if r.random() < (0.6 if direct[k] == 0 else 0.15):
            lodging[k] = r.choice([200000, 260000, 104000, 123457])
    fams = []
    for k in range(n):
        couple = r.random() < 0.35
        both = couple and r.random() < 0.7
        fams.append(
            dict(
                couple=couple,
                both=both,
                age=r.choice([75, 75, 75, 81, 40, 28]),
                se=r.choice([0, 0, 0, 0, -3000, 4000]),
                direct=direct[k],
                lodging=lodging[k],
                entered=not (mode == "missing" and k == n - 1),
            )
        )
    if mode == "short":
        fams[r.randrange(n)]["direct"] = max(
            0, fams[0]["direct"] - r.choice([12, 50000, 100])
        )
    if mode == "over":
        fams[r.randrange(n)]["direct"] += r.choice([1, 100000])
    nd = []
    for _ in range(r.choice([0, 1, 1, 1, 2, 3])):
        nd.append(
            dict(
                couple=r.random() < 0.2,
                age=r.choice([30, 24, 50, 19]),
                pay=r.choice(LIMITS),
                se=r.choice([0, 0, 0, -2000]),
                resid=r.choice([0, 0, 0, 1, 2]),
            )
        )
    lod = []
    for _ in range(r.choice([0, 0, 1, 1, 2]) if nd else r.choice([1, 2])):
        lod.append(
            dict(
                couple=r.random() < 0.2,
                pay=r.choice(LIMITS),
                resid=r.choice([0, 0, 0, 2, 1]),
                rent=r.choice([200000, 312000]),
                entered=r.random() < 0.5,
            )
        )
    return dict(
        i=i,
        year=year,
        bill=bill,
        mode=mode,
        fams=fams,
        nd=nd,
        lod=lod,
        region=r.choice(REGIONS),
        tenure=r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA"]),
        last=r.random() < 0.3,
        reform=r.random() < 0.08,
    )


RES = ["EVERY_JOINT_OCCUPIER", "HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"]


def situation(h):
    y = h["year"]
    people, units = [], []
    for k, f in enumerate(h["fams"]):
        ids = [f"t{k}"] + ([f"p{k}"] if f["couple"] else [])
        for j, name in enumerate(ids):
            v = dict(
                age=f["age"],
                is_household_head=k == 0 and j == 0,
                is_claimant_or_partner=True,
                is_liable_for_household_rent=j == 0 or f["both"],
                self_employment_income=f["se"] if j == 0 else 0,
            )
            if j == 0 and f["lodging"]:
                v["rent_paid_as_lodger"] = f["lodging"] / 100
            if h["mode"] == "personal":
                v["personal_rent"] = (
                    (f["direct"] + f["lodging"]) / 100 if j == 0 else 0
                )
            people.append((name, v))
        u = dict(members=ids)
        if h["mode"] not in ("personal", "none") and f["entered"]:
            u["benunit_rent"] = (f["direct"] + f["lodging"]) / 100
        units.append((f"b{k}", u))
    for tag, rows in (("n", h["nd"]), ("l", h["lod"])):
        for k, f in enumerate(rows):
            ids = [f"{tag}{k}"] + ([f"{tag}q{k}"] if f["couple"] else [])
            for j, name in enumerate(ids):
                v = dict(
                    age=f.get("age", 35),
                    is_claimant_or_partner=True,
                    is_liable_for_household_rent=False,
                    employment_income=f["pay"] * 52 if j == 0 else 0,
                    self_employment_income=f.get("se", 0) if j == 0 else 0,
                    weekly_hours=(20 if f["pay"] else 0) if j == 0 else 0,
                )
                if tag == "l" and j == 0:
                    v.update(
                        rent_paid_as_lodger=f["rent"] / 100,
                        householder_rent_agreement_type="COMMERCIAL",
                    )
                people.append((name, v))
            u = dict(
                members=ids, non_dependant_normally_resides_with=RES[f["resid"]]
            )
            if tag == "l" and f["entered"] and h["mode"] not in ("personal", "none"):
                u["benunit_rent"] = f["rent"] / 100
            units.append((f"{tag}b{k}", u))
    if h["last"]:
        people.reverse()
        units.reverse()

    def dated(d):
        return {k: (v if k == "members" else {y: v}) for k, v in d.items()}

    return dict(
        people={a: dated(b) for a, b in people},
        benunits={a: dated(b) for a, b in units},
        households=dict(
            home=dated(
                dict(
                    members=[a for a, _ in people],
                    rent=h["bill"] / 100,
                    tenure_type=h["tenure"],
                    region=h["region"],
                )
            )
        ),
    )


REFORM = {
    "gov.dwp.housing_benefit.means_test.withdrawal_rate": {
        "2015-01-01.2040-12-31": 0.5
    },
    "gov.dwp.housing_benefit.non_dep_deduction.amount[0].amount": {
        "2015-01-01.2040-12-31": 33.33
    },
}


def run_home(i):
    h = draw(i)
    try:
        sim = build(situation(h), REFORM if h["reform"] else None)
        y = h["year"]
        out = [pence(sim, DED, y), pence(sim, HB, y), pence(sim, CHARGE, y)]
        out[2] = [round(v / 52) for v in out[2] if v]
        rest = [pence(sim, v, y) for v in (ELIG, *OTHER[:2])]
        out.append(hashlib.sha256(repr(rest).encode()).hexdigest()[:6])
        out.append(sum(pence(sim, OTHER[2], y)) // 100)
        return i, out
    except Exception as e:
        return i, f"{type(e).__name__}: {e}"[:150]


def run_single(i):
    """Thirteen homes of one family, in one simulation for each year."""
    r = random.Random(f"one-{i}")
    y = 2015 + i
    people, units, homes = {}, {}, {}
    for k in range(13):
        ids = [f"a{k}"] + ([f"p{k}"] if r.random() < 0.4 else [])
        rent = r.randrange(200000, 1300000) / 100
        for j, n in enumerate(ids):
            people[n] = dict(
                age={y: r.choice([75, 80, 40, 67])},
                is_household_head={y: j == 0},
                employment_income={y: r.choice([0, 9000, 15000])},
                self_employment_income={y: r.choice([0, 0, -2500])},
            )
        units[f"b{k}"] = dict(members=ids)
        if i % 3:
            units[f"b{k}"]["benunit_rent"] = {y: rent}
        if i % 3 == 2 and k == 5:
            del units[f"b{k}"]["benunit_rent"]
        if r.random() < 0.5:  # a grown-up child in the family, or outside it
            people[f"n{k}"] = dict(age={y: 30}, is_claimant_or_partner={y: k % 2 == 1})
            if k % 2:
                units[f"nb{k}"] = dict(members=[f"n{k}"])
            else:
                units[f"b{k}"]["members"] = ids + [f"n{k}"]
            ids = ids + [f"n{k}"]
        homes[f"h{k}"] = dict(
            members=ids,
            rent={y: rent},
            region={y: r.choice(REGIONS)},
            tenure_type={
                y: r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY"])
            },
        )
    try:
        sim = build(dict(people=people, benunits=units, households=homes))
        d = hashlib.sha256()
        names = (DED, HB, ELIG, *OTHER, "pension_credit", "household_benefits")
        for n in names:
            d.update(np.asarray(sim.calculate(n, y)).tobytes())
        return f"one{y}", [d.hexdigest()[:16], sum(pence(sim, HB, y))]
    except Exception as e:
        return f"one{y}", f"{type(e).__name__}: {e}"[:150]


# ---------------------------------------------------------------- named cases
def base(rents, *, bill=1200000, sam="listed", y=2026, homes=1):
    """``rents``: for each tenant the raw benunit_rent entry, or None."""
    people, units, hh = {}, {}, {}
    for g in range(homes):
        names = []
        for k, e in enumerate(rents):
            n = f"t{g}{k}"
            names.append(n)
            people[n] = dict(
                age={y: 75},
                is_household_head={y: k == 0},
                is_liable_for_household_rent={y: True},
            )
            units[f"b{g}{k}"] = dict(members=[n])
            if e is not None:
                units[f"b{g}{k}"]["benunit_rent"] = e
        if sam:
            n = f"sam{g}"
            names.append(n)
            people[n] = dict(age={y: 30}, is_liable_for_household_rent={y: False})
            if sam == "listed":
                units[f"s{g}"] = dict(members=[n])
        hh[f"h{g}"] = dict(
            members=names,
            rent={y: bill / 100},
            tenure_type={y: "RENT_FROM_COUNCIL"},
        )
    return dict(people=people, benunits=units, households=hh)


M = [f"2026-{m:02d}" for m in range(1, 13)]
FORMS = {
    "2026": lambda a: {"2026": a},
    "m12": lambda a: {"month:2026-01:12": a},
    "y": lambda a: {"year:2026": a},
    "12m": lambda a: {m: a / 12 for m in M},
    "gap": lambda a: {m: a / 12 for m in M if m != "2026-03"},
    "half": lambda a: {m: a / 12 for m in M[:6]},
    "1m": lambda a: {"2026-01": a},
    "2x6": lambda a: {"month:2026-01:6": a / 2, "month:2026-07:6": a / 2},
    "m24": lambda a: {"month:2026-01:24": a},
    "y2": lambda a: {"year:2026:2": a},
    "jul12": lambda a: {"month:2025-07:12": a},
    "apr12": lambda a: {"month:2026-04:12": a},
    "day": lambda a: {"2026-01-01": a},
    "bare": lambda a: a,
    "both": lambda a: {"2026": a, "month:2026-01:12": a},
    "yrs": lambda a: {"2025": a, "2026": a},
    "yrsm": lambda a: {"month:2025-01:12": a, "month:2026-01:12": a},
    "null": lambda a: {"2026": None},
}


def cases():
    c = {}
    f = FORMS
    for n in f:
        c[f"3|{n}"] = base([f[n](2300), f[n](9700)])
        c[f"3|{n}|r"] = base([f[n](9700), f[n](2300)])
        c[f"3|{n}+2026"] = base([f[n](2300), f["2026"](9700)])
        c[f"3|2026+{n}"] = base([f["2026"](2300), f[n](9700)])
        c[f"3|m12+{n}"] = base([f["m12"](2300), f[n](9700)])
        c[f"3|{n}+m12"] = base([f[n](2300), f["m12"](9700)])
        c[f"3|y+{n}"] = base([f["y"](2300), f[n](9700)])
        c[f"3|{n}+12m"] = base([f[n](2300), f["12m"](9700)])
        c[f"3|{n}+none"] = base([f[n](2300), None])
        c[f"3|none+{n}"] = base([None, f[n](9700)])
        c[f"1|{n}"] = base([f[n](12000)])
        c[f"1x2|{n}"] = base([f[n](12000)], homes=2)
        c[f"4|{n}"] = base([f[n](2000), f[n](4000), f[n](6000)])
        c[f"4|{n},2026,m12"] = base([f[n](2000), f["2026"](4000), f["m12"](6000)])
        c[f"3x2|{n}"] = base([f[n](2300), f[n](9700)], homes=2)
        c[f"3u|{n}"] = base([f[n](3000), f[n](9000)], sam="unlisted")
        c[f"3u|{n}+none"] = base([f[n](3000), None], sam="unlisted")
        c[f"3u|none+{n}"] = base([None, f[n](9000)], sam="unlisted")
        c[f"1u|{n}"] = base([f[n](12000)], sam="unlisted")
    # Two different one-family homes, each with its own way of writing.
    for a in ("m12", "y", "2026", "12m", "gap"):
        for b in ("m12", "y", "2026", "12m", "gap"):
            s = base([f[a](2300)], bill=230000, sam=None)
            t = base([f[b](9700)], bill=970000, sam=None)
            ren = {}
            for ent in t:
                ren[ent] = {}
                for k, v in t[ent].items():
                    v = dict(v)
                    if "members" in v:
                        v["members"] = ["z" + m for m in v["members"]]
                    ren[ent]["z" + k] = v
            c[f"2h|{a}|{b}"] = {k: {**s[k], **ren[k]} for k in s}
    # Tenants whose own families are not listed.
    s = base([f["2026"](12000), None])
    del s["benunits"]["b01"]
    c["tenant unlisted"] = s
    s = base([f["2026"](3000), f["2026"](9000)])
    del s["benunits"]["b00"], s["benunits"]["b01"]
    c["both tenants unlisted"] = s
    # Axes, with the last family listed or not, and rents given or not.
    for sam in ("listed", "unlisted"):
        for lab, rents in (
            ("full", [f["2026"](3000), f["2026"](9000)]),
            ("part", [f["2026"](3000), None]),
            ("part2", [None, f["m12"](9000)]),
        ):
            s = base(rents, sam=sam)
            s["axes"] = [
                [dict(name="employment_income", min=0, max=20000, count=3, period=2026, index=2)]
            ]
            c[f"axis pay|{sam}|{lab}"] = s
            s = base(rents, sam=sam)
            s["axes"] = [
                [dict(name="benunit_rent", min=0, max=12000, count=3, period=2026)]
            ]
            c[f"axis rent|{sam}|{lab}"] = s
    s = base([None, None])
    s["axes"] = [
        [
            dict(name="benunit_rent", min=3000, max=9000, count=2, period=2026, index=0),
            dict(name="benunit_rent", min=9000, max=3000, count=2, period=2026, index=1),
        ]
    ]
    c["axis two rents"] = s
    return c


def lodger_cases():
    """Beside the head: others given as (couple, both liable, direct, lodging)."""
    c = {}
    kinds = {
        "couple both": [(1, 1, 0, 2000)],
        "couple one": [(1, 0, 0, 2000)],
        "couple direct": [(1, 1, 3000, 0)],
        "couple direct+lodging": [(1, 1, 3000, 2000)],
        "two couples": [(1, 1, 0, 2000), (1, 1, 0, 2000)],
        "two couples uneven": [(1, 1, 0, 2000), (1, 0, 0, 1000)],
        "couple+single": [(1, 1, 0, 2000), (0, 1, 0, 2000)],
        "couple direct+single": [(1, 1, 3000, 0), (0, 1, 0, 2000)],
        "two couples direct": [(1, 1, 3000, 0), (1, 1, 1000, 0)],
        "single lodging": [(0, 1, 0, 2000)],
        "single nothing": [(0, 1, 0, 0)],
        "couple nothing": [(1, 1, 0, 0)],
        "two single nothing": [(0, 1, 0, 0), (0, 1, 0, 0)],
        "two single lodging": [(0, 1, 0, 2000), (0, 1, 0, 2000)],
        "two single lodging uneven": [(0, 1, 0, 1000), (0, 1, 0, 3000)],
        "two single, one direct 100": [(0, 1, 100, 2000), (0, 1, 0, 2000)],
        "two single, one direct 100, no lodging": [(0, 1, 100, 0), (0, 1, 0, 2000)],
        "two single direct": [(0, 1, 1000, 0), (0, 1, 3000, 0)],
        "three single lodging": [(0, 1, 0, 2000)] * 3,
        "single direct": [(0, 1, 3000, 0)],
    }
    for name, others in kinds.items():
        for lodger in ("com", "com+rent", "couple", "liable", "unknown", "noncom", "none"):
            for sam in (0, 1, 2, 3):
                if sam and lodger not in ("com", "none"):
                    continue
                for bill in (12000, 0):
                    if bill == 0 and (sam or lodger != "com" or any(o[2] for o in others)):
                        continue
                    for entry in ("all", "none"):
                        if entry == "none" and (sam or lodger != "com"):
                            continue
                        c[f"{name}|{lodger}|sam{sam}|{bill}|{entry}"] = lodger_home(
                            others, lodger, sam, bill, entry
                        )
    return c


def lodger_home(others, lodger, sam, bill, entry):
    y = 2026
    people, units = {}, {}
    head = bill - sum(o[2] for o in others)
    people["a"] = dict(
        age=75, is_household_head=True, is_liable_for_household_rent=True
    )
    units["a"] = dict(members=["a"], benunit_rent=head)
    for k, (couple, both, direct, lodging) in enumerate(others):
        ids = [f"o{k}"] + ([f"oo{k}"] if couple else [])
        for j, n in enumerate(ids):
            people[n] = dict(
                age=75,
                is_household_head=False,
                is_liable_for_household_rent=bool(j == 0 or both),
            )
            if j == 0:
                people[n]["rent_paid_as_lodger"] = lodging
        units[f"o{k}"] = dict(members=ids, benunit_rent=direct + lodging)
    if lodger != "none":
        ids = ["l", "lp"] if lodger == "couple" else ["l"]
        for j, n in enumerate(ids):
            people[n] = dict(
                age=75 if lodger == "com+rent" else 30,
                is_household_head=False,
                is_liable_for_household_rent=lodger == "liable",
            )
        people["l"]["rent_paid_as_lodger"] = 2000
        people["l"]["householder_rent_agreement_type"] = {
            "unknown": "UNKNOWN",
            "noncom": "NON_COMMERCIAL",
        }.get(lodger, "COMMERCIAL")
        units["l"] = dict(members=ids)
        if lodger in ("com+rent", "couple", "liable"):
            units["l"]["benunit_rent"] = 2000
    if sam:
        people["sam"] = dict(
            age=30, is_household_head=False, is_liable_for_household_rent=False
        )
        units["sam"] = dict(
            members=["sam"], non_dependant_normally_resides_with=RES[sam - 1]
        )
    for p in people.values():
        p["is_claimant_or_partner"] = True
    if entry == "none":
        for u in units.values():
            u.pop("benunit_rent", None)

    def dated(d):
        return {k: (v if k == "members" else {y: v}) for k, v in d.items()}

    return dict(
        people={k: dated(v) for k, v in people.items()},
        benunits={k: dated(v) for k, v in units.items()},
        households=dict(
            home=dated(
                dict(
                    members=list(people), rent=bill, tenure_type="RENT_FROM_COUNCIL"
                )
            )
        ),
    )


CASES = {}


def run_case(key):
    try:
        sim = build(CASES[key])
        return key, [pence(sim, v, 2026) for v in (DED, HB, ELIG)]
    except Exception as e:
        return key, f"{type(e).__name__}: {e}"[:110]


def work(job):
    warnings.simplefilter("ignore")
    kind, arg = job
    if time.time() > END:
        return None
    return {"h": run_home, "s": run_single, "c": run_case}[kind](arg)


END = 0


def pack(out):
    text = json.dumps(out, separators=(",", ":"), sort_keys=True)
    b = base64.b64encode(zlib.compress(text.encode(), 9)).decode()
    lines = [b[i : i + 388] for i in range(0, len(b), 388)]
    # The first 58 lines are read from the log's list of errors.
    first = [f"E  {i:03d}{x}" for i, x in enumerate(lines) if i < 58]
    rest = [f"Q  {i:03d}{x}" for i, x in enumerate(lines) if i >= 58]
    return "\n".join([*first, f"PAYLOAD {len(lines)}", *rest])


def collect(jobs):
    global END
    END = time.time() + 960
    property_system()
    t0 = time.time()
    with mp.get_context("fork").Pool(4, maxtasksperchild=60) as pool:
        got = [g for g in pool.imap_unordered(work, jobs, chunksize=2) if g]
    out = {str(k): v for k, v in got}
    out["_"] = [len(jobs), len(got), round(time.time() - t0)]
    return out


def test_homes():
    jobs = [("s", i) for i in range(16)] + [("h", i) for i in range(500)]
    pytest.fail(pack(collect(jobs)), pytrace=False)
