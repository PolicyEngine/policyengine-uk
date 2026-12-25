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



GROUPS = {
    "person": ["personal", "personal_part", "joint_lodger", "arrears"],
    "family": ["family_rents", "family_part"],
    "sharers": ["sharers", "couple_share"],
    "share": ["share_given"],
}
GROUPS["household"] = [k for k in KINDS if not any(k in g for g in GROUPS.values())]
MONEY = ["household_net_income", "hbai_household_net_income_ahc", "household_net_income_ahc", "housing_costs", "universal_credit", "housing_benefit",
         "council_tax_benefit", "income_tax", "pension_credit", "income_support", "esa_income", "jsa_income"]


def group_homes(group, year, reps, mode):
    """An input entered for one person counts as entered for all in the
    simulation, so each group has its own simulation."""
    rng = random.Random(f"{group}{year}{mode}")
    hs = [(k, *home(k, rng)) for k in GROUPS[group] for _ in range(reps)]
    for _, people, fams, _ in hs:
        if mode == "all":
            continue
        for p in people.values():
            if p.get("employment_income", 0) > 9_000:
                p["employment_income"] = 4_000
        for names, f in fams:
            f["would_claim_uc"] = mode == "uc"
            if mode == "hb":
                people[names[0]]["housing_benefit_reported"] = 3_000
    return hs


def get(sim, n, year):
    return np.asarray(sim.calculate(n, year, map_to="household"), dtype=float)


@pytest.mark.parametrize("group", GROUPS)
def test_bits(group):
    out = []
    for year in (2015, 2019, 2023, 2025, 2026, 2030):
        values = everything(build(group_homes(group, year, 6, "all"), year), year)
        h = lambda v: v.encode() if isinstance(v, str) else v.tobytes()
        buckets = {}
        for n in sorted(values):
            buckets.setdefault(int(hashlib.sha256(n.encode()).hexdigest(), 16) % 12, []).append(n.encode() + h(values[n]))
        out.append(f"BITS {group} {year} n={len(values)} err={sum(isinstance(v, str) for v in values.values())} " + " ".join(hashlib.sha256(b"".join(buckets[b])).hexdigest()[:6] for b in sorted(buckets)))
    show("\n".join(out))


@pytest.mark.parametrize("group", GROUPS)
def test_fault(group):
    hs = group_homes(group, 2026, 10, "uc")
    a, b = build(hs, 2026), build(hs, 2026, {RENT: {"2026": 0.1}})
    show(f"FAULT {group} homes={len(hs)} homes whose result moves: " + " ".join(f"{n}={(np.abs(get(a, n, 2026) - get(b, n, 2026)) > 0.02).sum()}" for n in MONEY))


@pytest.mark.parametrize("mode", ["uc", "hb", "all"])
@pytest.mark.parametrize("group", GROUPS)
@pytest.mark.parametrize("when", [2016, 2020, 2024, 2026])
def test_moves(group, mode, when):
    out = []
    for year in (when,):
        hs = group_homes(group, year, 6 if group == "household" else 20, mode)
        z = build(hs, year)
        zv = {n: get(z, n, year) for n in MONEY}
        kind = np.array([h[0] for h in hs])
        out.append(f"RENT {group} {mode} {year} homes={len(hs)} hb>0={(zv['housing_benefit'] > 0).sum()} uc>0={(zv['universal_credit'] > 0).sum()} eligible>0={(get(z, 'uc_eligible_rent', year) > 0).sum()}")
        for rate in {2016: (0.1, -1), 2020: (0.1,), 2024: (0.1, 0.333), 2026: (0.1, -0.25, -1)}[year]:
            a = build(hs, year, {RENT: {str(year): rate}})
            b = build(hs, year, times=1 + rate)
            av = {n: get(a, n, year) for n in MONEY}
            bv = {n: get(b, n, year) for n in MONEY}
            gaps = {n: np.abs(av[n] - bv[n]) for n in MONEY}
            line = f"SAME {group} {mode} {year} {rate} worst={max(g.max() for g in gaps.values()):.3f}"
            for n, g in gaps.items():
                if (g > 0.05).any():
                    i = int(np.argmax(g))
                    line += f" | {n} x{(g > 0.05).sum()} {sorted(set(kind[g > 0.05]))} reform {av[n][i]:.2f} entered {bv[n][i]:.2f} recorded {zv[n][i]:.2f}"
            out.append(line)
            if rate != 0.1:
                continue
            d = {n: av[n] - zv[n] for n in MONEY}
            ahc = d["hbai_household_net_income_ahc"]
            moves = []
            for k in dict.fromkeys(kind):
                m = kind == k
                moves.append(f"{k}:{(ahc[m] < -0.02).sum()}/{(abs(ahc[m]) <= 0.02).sum()}/{(ahc[m] > 0.02).sum()} " + " ".join(f"{n}={(abs(d[n][m]) > 0.02).sum()}" for n in MONEY[4:] if (abs(d[n][m]) > 0.02).any()))
            out.append("MOVE lose/same/gain " + "; ".join(moves))
            rent = np.array([h[3]["rent"] for h in hs])
            odd = [i for i in np.flatnonzero(ahc > 0.02) if kind[i] != "negative"][:2]
            odd += [i for i in np.flatnonzero(ahc < -0.1 * np.maximum(rent, 0) - 0.05)][:2]
            for i in odd:
                out.append(f"ODD {mode} {year} {ahc[i]:.2f} {kind[i]} " + " ".join(f"{n}={v[i]:.0f}" for n, v in d.items() if abs(v[i]) > 0.02) + f" {hs[i][1:]}"[:420])
    pytest.fail("OUT " + " ## ".join(out), pytrace=False)
