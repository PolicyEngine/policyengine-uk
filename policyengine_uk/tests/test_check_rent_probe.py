"""Throwaway look at made-up households. Not for merging."""

import hashlib
import random

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
RENT = "gov.contrib.policyengine.economy.rent"
YEARS = [2015, 2017, 2019, 2021, 2023, 2024, 2025, 2026, 2030]
REGIONS = ["NORTH_EAST", "LONDON", "SOUTH_WEST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
TENURES = ["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY"]
GIVEN = {
    "rent", "personal_rent", "benunit_rent", "rent_paid_as_lodger",
    "rent_paid_as_boarder", "rent_after_contributed_change",
}
KINDS = [
    "single", "couple", "family", "pensioner", "sharers", "couple_share",
    "personal", "personal_part", "family_rents", "family_part", "lodger",
    "boarder", "relative", "owner_lodger", "nondep", "joint_lodger", "arrears",
    "negative", "zero", "share_given", "nested",
]


def adult(rng, **more):
    out = {"age": rng.choice([19, 24, 30, 34, 35, 45, 58])}
    if rng.random() < 0.6:
        out["employment_income"] = rng.choice([0, 3_000, 9_000, 16_000, 25_000, 60_000])
    if rng.random() < 0.15:
        out["sublet_income"] = rng.choice([1_000, 9_000])
    if rng.random() < 0.15:
        out["savings"] = 1_000
    out.pop("savings", None)
    return {**out, **more}


def home(kind, rng):
    """People, families, household, with every rent in whole hundreds."""
    r = lambda: 100 * rng.choice([10, 26, 40, 52, 60, 78, 90, 120, 200, 300])
    head = adult(rng, is_household_head=True)
    people, fams = {"h": head}, [(["h"], {})]
    hh = {
        "region": rng.choice(REGIONS), "tenure_type": rng.choice(TENURES), "rent": r(),
        "council_tax": rng.choice([0, 1_200, 2_000]),
    }
    com = rng.choice(["COMMERCIAL", "UNKNOWN", "NON_COMMERCIAL"])
    if kind in ("couple", "family", "couple_share"):
        people["p"] = adult(rng)
        fams[0][0].append("p")
    if kind == "family":
        for i in range(rng.choice([1, 2, 4])):
            people[f"c{i}"] = {"age": rng.choice([1, 6, 12, 17])}
            fams[0][0].append(f"c{i}")
    if kind == "pensioner":
        head.update(age=rng.choice([66, 72, 85]), state_pension=rng.choice([0, 6_000, 11_000]))
        if rng.random() < 0.4:
            people["p"] = {"age": rng.choice([60, 80])}
            fams[0][0].append("p")
    if kind in ("sharers", "couple_share"):
        people["s"] = adult(rng)
        fams.append((["s"], {"liable_for_share_of_household_rent": True}))
        if rng.random() < 0.4:
            people["d"] = adult(rng, age=26)
            fams.append((["d"], {}))
    if kind in ("personal", "personal_part", "family_rents", "family_part", "joint_lodger", "arrears"):
        a, b = r(), r()
        extra = 1_000 if kind.endswith("part") else 0
        hh["rent"] = a + b + extra
        head["is_liable_for_household_rent"] = True
        people["s"] = adult(rng, is_liable_for_household_rent=True, householder_rent_agreement_type=com)
        fams.append((["s"], {}))
        if kind.startswith("family"):
            fams[0][1]["benunit_rent"], fams[1][1]["benunit_rent"] = a, b
        else:
            head["personal_rent"], people["s"]["personal_rent"] = a, b
        if kind in ("joint_lodger", "arrears"):
            paid = r()
            owed = paid + (r() if kind == "arrears" else 0)
            people["l"] = adult(rng, is_liable_for_household_rent=False,
                                householder_rent_agreement_type=com, rent_paid_as_lodger=paid,
                                personal_rent=owed)
            fams.append((["l"], {}))
        if rng.random() < 0.5:
            people["d"] = adult(rng, is_liable_for_household_rent=False, age=26, personal_rent=0)
            fams.append((["d"], {}))
    if kind in ("lodger", "boarder", "owner_lodger", "nested"):
        if rng.random() < 0.4:
            head["age"] = 75
        key = "rent_paid_as_boarder" if kind == "boarder" else "rent_paid_as_lodger"
        people["l"] = adult(rng, **{key: r()}, householder_rent_agreement_type=com)
        fams.append((["l"], {}))
        if rng.random() < 0.5:
            people["lp"] = adult(rng)
            fams[-1][0].append("lp")
        if kind == "owner_lodger":
            hh.update(rent=0, tenure_type="OWNED_WITH_MORTGAGE", mortgage_interest_repayment=4_000)
        if kind == "nested":
            people["l2"] = adult(rng, rent_paid_as_boarder=r())
            fams.append((["l2"], {}))
    if kind == "relative":
        people["l"] = adult(rng, rent_paid_as_lodger=r(), householder_rent_agreement_type=com,
                            householder_relationship=rng.choice(["CLOSE_RELATIVE", "PARENT"]))
        fams.append((["l"], {}))
    if kind == "nondep":
        people["d"] = adult(rng, age=rng.choice([20, 26, 50]))
        fams.append((["d"], {}))
    if kind == "negative":
        hh["rent"] = -r()
        if rng.random() < 0.5:
            people["l"] = adult(rng, rent_paid_as_lodger=-r())
            fams.append((["l"], {}))
    if kind == "zero":
        hh["rent"] = 0
    if kind == "share_given":
        people["s"] = adult(rng)
        fams.append((["s"], {"share_of_household_rent": 0.4, "liable_for_share_of_household_rent": rng.random() < 0.5}))
        fams[0][1]["share_of_household_rent"] = 0.6
    for _, f in fams:
        f["would_claim_uc"] = rng.random() < 0.7
        for v in ("would_claim_housing_benefit", "would_claim_pc"):
            f[v] = True
    return people, fams, hh


def homes(year, reps=6):
    rng = random.Random(year)
    return [(k, *home(k, rng)) for k in KINDS for _ in range(reps)]


def build(hs, year, reform=None, times=1):
    def dated(values):
        return {n: {year: round(v * times, 4) if n in GIVEN else v} for n, v in values.items()}

    P, B, H = {}, {}, {}
    for i, (_, people, fams, hh) in enumerate(hs):
        for n, v in people.items():
            P[f"{n}_{i}"] = dated(v)
        for j, (names, v) in enumerate(fams):
            B[f"f_{i}_{j}"] = {"members": [f"{n}_{i}" for n in names], **dated(v)}
        H[f"H_{i}"] = {"members": [f"{n}_{i}" for n in people], **dated(hh)}
    return Simulation(situation={"people": P, "benunits": B, "households": H}, reform=reform)


SKIP = {"person_id", "benunit_id", "household_id"}


def everything(sim, year, names=None):
    out = {}
    variables = sim.tax_benefit_system.variables
    for n in sorted(names or variables):
        if n in SKIP or n == "rent_after_contributed_change" or str(variables[n].definition_period) not in ("year", "DateUnit.YEAR"):
            continue
        try:
            v = np.asarray(sim.calculate(n, year))
        except Exception as e:
            out[n] = type(e).__name__
            continue
        out[n] = v if v.dtype.kind in "fiub" else v.astype(str)
    return out


def show(text):
    lines = []
    for line in text.split("\n"):
        lines += [line[i : i + 380] for i in range(0, len(line), 380)] or [""]
    pytest.fail("\n".join(lines), pytrace=False)


@pytest.mark.parametrize("year", YEARS)
def test_bits(year):
    values = everything(build(homes(year), year), year)
    names = sorted(values)
    h = lambda v: hashlib.sha256(v.encode() if isinstance(v, str) else v.tobytes()).hexdigest()
    groups = {}
    for n in names:
        groups.setdefault(int(hashlib.sha256(n.encode()).hexdigest(), 16) % 40, []).append(n + h(values[n]))
    bad = sum(isinstance(v, str) for v in values.values())
    show(f"BITS {year} n={len(names)} err={bad} " + " ".join(hashlib.sha256("".join(groups[g]).encode()).hexdigest()[:6] for g in sorted(groups)))


@pytest.mark.parametrize("year", [2015, 2026])
def test_names(year):
    values = everything(build(homes(year), year), year)
    h = lambda v: hashlib.sha256(v.encode() if isinstance(v, str) else v.tobytes()).hexdigest()
    show(f"NAMES {year}\n" + "".join(h(values[n])[:4] for n in sorted(values)))


def test_values():
    out = []
    for year, idx in ((2015, [322,479,534,535,539,564,582,590,596,597,635,653,695,900,1138,1139,1177,1183,1184,1237,1238,1268,1269,1322]), (2026, [322,617,635,900])):
        sim = build(homes(year), year)
        values = everything(sim, year)
        names = sorted(values)
        for i in idx:
            v = values[names[i]].astype(float)
            out.append(f"VAL {year} {names[i]} sum={v.sum()!r} max={v.max()!r} pence={hashlib.sha256((np.round(v, 2) + 0.0).tobytes()).hexdigest()[:8]} {[float(x) for x in v[v != 0][:4]]}")
    show("\n".join(o[:330] for o in out))


def test_order():
    out = []
    def pensioner(**f):
        return ("x", {"h": {"age": 80, "is_household_head": True}}, [(["h"], {"would_claim_housing_benefit": True, "would_claim_pc": True, **f})], {"rent": 6000, "tenure_type": "RENT_FROM_COUNCIL", "region": "WALES"})
    young = ("y", {"h": {"age": 30, "is_household_head": True}}, [(["h"], {"would_claim_housing_benefit": True, "would_claim_uc": True})], {"rent": 6000, "tenure_type": "RENT_FROM_COUNCIL", "region": "WALES"})
    sets = {"alone": [pensioner()], "with_young": [pensioner(), young], "ct": [(*pensioner()[:3], {**pensioner()[3], "council_tax": 1200})]}
    for year in (2016, 2026):
        for name, hs in sets.items():
            for first in ("housing_benefit", "household_net_income", "hbai_household_net_income_ahc", "universal_credit"):
                s = build(hs, year)
                s.calculate(first, year)
                out.append(f"ORDER {year} {name} first={first}: HB={float(s.calculate('housing_benefit', year)[0]):.0f} PC={float(s.calculate('pension_credit', year)[0]):.0f} net={float(s.calculate('household_net_income', year)[0]):.0f}")
        hs = homes(year)
        s = build(hs, year)
        hb = np.asarray(s.calculate("housing_benefit", year))
        out.append(f"ORDER {year} homes: HB>0 for {(hb > 0).sum()} eligible {np.asarray(s.calculate('housing_benefit_eligible', year)).sum()} entitled {(np.asarray(s.calculate('housing_benefit_entitlement', year)) > 0).sum()} precap {(np.asarray(s.calculate('housing_benefit_pre_benefit_cap', year)) > 0).sum()} would {np.asarray(s.calculate('would_claim_housing_benefit', year)).sum()} renting {np.asarray(s.calculate('benunit_is_renting', year)).sum()} PCage {np.asarray(s.calculate('meets_pension_credit_age_conditions', year)).sum()}")
    show("\n".join(out))
