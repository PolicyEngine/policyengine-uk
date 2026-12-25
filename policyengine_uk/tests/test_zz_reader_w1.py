"""Throwaway reader's test: prints tables. Not for merging."""

import zlib
from decimal import ROUND_FLOOR, Decimal as D

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

SYS = CountryTaxBenefitSystem()
HAS = {n for n in ("pre_transfer_dla_weekly", "uc_young_adult_housing_costs_excluded", "foster_parent_work_agreed_for_free_hours") if n in SYS.variables}
REGIONS = ["LONDON", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTHERN_IRELAND"]
CAT = ["NONE", "STANDARD", "ENHANCED"]


def birth(year, age, month):
    return (year - age - (month > 9)) * 10000 + month * 100 + 15


def draw(year, n, seed, young=False, foster=False):
    r = np.random.default_rng(seed + year)
    ppl, bus, hhs = {}, {}, {}
    for h in range(n):
        names = []
        for f in range(1 + int(r.random() < 0.25)):
            adults = 1 + int(r.random() < 0.5)
            kids = int(r.integers(0, 3)) if not foster else int(r.integers(1, 4))
            mem = []
            for a in range(adults):
                k = f"h{h}f{f}a{a}"
                pay = float(r.choice([0, 0, 1000, 9000, 12_000, 30_000, 60_000, 100_000, 100_001, 130_000]))
                p = {
                    "age": int(r.integers(16, 25)) if young else int(r.choice([19, 25, 38, 50, 67, 80])),
                    "employment_income": pay,
                    "self_employment_income": float(r.choice([0, 0, 0, -5000, 7000])),
                    "is_claimant_or_partner": True,
                    "is_parent": kids > 0,
                }
                if not young and r.random() < 0.4:
                    p["pip_dl_category"] = str(r.choice(CAT))
                    p["pip_m_category"] = str(r.choice(CAT))
                if foster and r.random() < 0.2:
                    p["uc_limited_capability_for_WRA"] = True
                ppl[k] = p
                mem.append(k)
            for c in range(kids):
                k = f"h{h}f{f}c{c}"
                age = int(r.integers(0, 5)) if foster else int(r.integers(0, 17))
                p = {"age": age, "date_of_birth": birth(year, age, int(r.integers(1, 13))), "is_claimant_or_partner": False}
                if foster and r.random() < 0.6:
                    p["is_looked_after_by_local_authority"] = True
                ppl[k] = p
                mem.append(k)
            bus[f"h{h}f{f}"] = {"members": mem, "would_claim_uc": bool(r.random() < 0.8)}
            names += mem
        hhs[f"h{h}"] = {
            "members": names,
            "region": str(r.choice(REGIONS)),
            "tenure_type": str(r.choice(["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT", "RENT_FROM_HA"])),
            "rent": float(r.choice([0, 4000, 9000])),
            "council_tax": 1500.0,
        }
    return ppl, bus, hhs


def sim(d, year, extra=None, reform=None):
    def w(g):
        return {k: {a: (b if a == "members" else {year: b}) for a, b in v.items()} for k, v in g.items()}

    ppl, bus, hhs = d
    x = extra or {}
    ppl = {k: {**v, **x.get(k, {})} for k, v in ppl.items()}
    bus = {k: {**v, **x.get(k, {})} for k, v in bus.items()}
    return Simulation(situation={"people": w(ppl), "benunits": w(bus), "households": w(hhs)}, **({"reform": reform} if reform else {}))


OUT = ["household_net_income", "gov_spending", "household_benefits", "hbai_household_net_income", "universal_credit", "uc_housing_costs_element", "housing_benefit", "extended_childcare_entitlement", "universal_childcare_entitlement", "tax_free_childcare", "income_tax", "council_tax_benefit"]


def digest(s, year):
    cells, crc = [], 0
    for n in OUT:
        v = np.asarray(s.calculate(n, year))
        crc = zlib.crc32(np.round(v, 2).astype(np.float32).tobytes(), crc)
        cells.append(f"{v.sum():.2f}")
    return f"{crc:08x} " + " ".join(cells)


REFORMS = {
    "none": None,
    "pip0": {"gov.dwp.pip.daily_living.standard": {"2015-01-01.2035-12-31": 0}},
    "upr": {"gov.contrib.benefit_uprating.all": {"2015-01-01.2035-12-31": 0.1}},
}


@pytest.mark.parametrize("part", [0, 1, 2])
def test_default(part):
    rows = []
    for year in range(2015, 2029)[part::3]:
        for name, kw in (("mix", {}), ("yng", {"young": True}), ("fos", {"foster": True})):
            for rn, rf in REFORMS.items():
                if rn != "none" and (name != "mix" or year % 5):
                    continue
                rows.append(f"DEF {year} {name} {rn} " + digest(sim(draw(year, 70, 11, **kw), year, reform=rf), year))
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


def pence(x):
    return D(str(round(float(x), 2)))


@pytest.mark.skipif("pre_transfer_dla_weekly" not in HAS, reason="main")
def test_pip():
    maxw = {2015: 0, 2016: 38, 2017: 53, 2018: 53, 2019: 52, 2020: 0, 2021: 10, 2022: 53, 2023: 53, 2024: 53, 2025: 53, 2026: 53, 2027: 52, 2028: 0}
    rows, n, bad, later = [], 0, [], []
    rates = {}
    for year in maxw:
        p = SYS.parameters(f"{year}-04-30").gov.dwp
        dl = [D(0), pence(p.pip.daily_living.standard), pence(p.pip.daily_living.enhanced)]
        m = [D(0), pence(p.pip.mobility.standard), pence(p.pip.mobility.enhanced)]
        lo = pence(p.dla.self_care.lower)
        rates[year] = (dl, m, lo)
        care, mob = [D(0), lo, dl[1], dl[2]], m
        cases = [(a, b, i, j) for a in range(4) for b in range(3) for i in range(3) for j in range(3) if a + b]
        for weeks, region in ((1, "NORTHERN_IRELAND"), (99, "NORTHERN_IRELAND"), (-3, "NORTHERN_IRELAND"), (20, "WALES")):
            ppl = {f"p{k}": {"age": 40, "pip_dl_category": CAT[c[2]], "pip_m_category": CAT[c[3]], "pre_transfer_dla_weekly": float(care[c[0]] + mob[c[1]]), "ni_pip_supplementary_payment_weeks": weeks} for k, c in enumerate(cases)}
            d = (ppl, {f"b{k}": {"members": [f"p{k}"]} for k in range(len(cases))}, {f"h{k}": {"members": [f"p{k}"], "region": region} for k in range(len(cases))})
            got = sim(d, year).calculate("ni_pip_supplementary_payment", year)
            for c, g in zip(cases, got):
                loss = care[c[0]] + mob[c[1]] - dl[c[2]] - m[c[3]]
                e = D(0)
                if region != "WALES" and dl[c[2]] + m[c[3]] > 0 and loss >= 10 and year >= 2016:
                    e = (loss * D("0.75")).quantize(D("0.01"), ROUND_FLOOR) * min(max(weeks, 0), maxw[year])
                n += 1
                if abs(float(e) - g) > 0.005:
                    bad.append(f"{year} {c} w{weeks} exp {e} got {g:.2f}")
    rows.append(f"PIP exhaustive {n} cases, {len(bad)} off: " + "; ".join(bad[:6]))
    # Second tax year: DLA and PIP both fixed at reassessment in the year before.
    for y0 in (2022, 2023, 2024, 2025):
        (dl0, m0, lo0), (dl1, m1, _) = rates[y0], rates[y0 + 1]
        lost = []
        for a in range(4):
            for b in range(3):
                for i in range(3):
                    for j in range(3):
                        pip0 = dl0[i] + m0[j]
                        dla0 = [D(0), lo0, dl0[1], dl0[2]][a] + m0[b]
                        if pip0 == 0 or dla0 - pip0 < 10:
                            continue
                        law = ((dla0 - pip0) * D("0.75")).quantize(D("0.01"), ROUND_FLOOR)
                        s = sim(({"p": {"age": 40, "pip_dl_category": CAT[i], "pip_m_category": CAT[j], "pre_transfer_dla_weekly": float(dla0), "ni_pip_supplementary_payment_weeks": 1}}, {"b": {"members": ["p"]}}, {"h": {"members": ["p"], "region": "NORTHERN_IRELAND"}}), y0 + 1)
                        lost.append((float(law) - float(s.calculate("ni_pip_supplementary_payment", y0 + 1)[0]), f"DLA {dla0} PIP {pip0} law {law} model {s.calculate('ni_pip_supplementary_payment', y0 + 1)[0]:.2f}"))
        lost.sort(reverse=True)
        rows.append(f"PIP moved {y0}, weeks in {y0+1}: {sum(l[0] > 0.004 for l in lost)}/{len(lost)} short; " + " | ".join(l[1] for l in lost[:4]))
    # Half-year PIP entered as money received.
    s = sim(({"p": {"age": 40, "pip": 82.30 * 26, "pre_transfer_dla_weekly": 139.75, "ni_pip_supplementary_payment_weeks": 26}}, {"b": {"members": ["p"]}}, {"h": {"members": ["p"], "region": "NORTHERN_IRELAND"}}), 2025)
    rows.append(f"PIP 26 weeks received as annual money: {s.calculate('ni_pip_supplementary_payment', 2025)[0]:.2f} vs 43.08*26={43.08*26:.2f}")
    # Drawn homes: everything given inputs; which outputs move, and by what.
    moved = {}
    for year in range(2015, 2029):
        d = draw(year, 60, 5)
        x = {k: {"pre_transfer_dla_weekly": 150.0, "ni_pip_supplementary_payment_weeks": 30} for k in d[0]}
        a, b = sim(d, year), sim(d, year, x)
        pay = b.calculate("ni_pip_supplementary_payment", year, map_to="household")
        for v in OUT + ["income_support", "pension_credit", "esa_income", "child_benefit", "hbai_benefits"]:
            da = np.asarray(b.calculate(v, year)) - np.asarray(a.calculate(v, year))
            if np.any(np.abs(da) > 0.05):
                exact = len(da) == len(pay) and np.abs(da - pay).max() < 0.1
                moved.setdefault(v, []).append(f"{year}{'=' if exact else '!'}{int((np.abs(da) > .05).sum())}")
        neg = (np.asarray(b.calculate("household_net_income", year)) - np.asarray(a.calculate("household_net_income", year))).min()
        if neg < -0.05:
            rows.append(f"LOSER {year} {neg}")
    rows += [f"MOVES {k}: {' '.join(v)}" for k, v in moved.items()]
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


@pytest.mark.skipif("uc_young_adult_housing_costs_excluded" not in HAS, reason="main")
def test_young():
    rows, n, bad, moved, kinds = [], 0, [], {}, {}
    excl = {("GB", 2016): (5, 365), ("GB", 2017): (365, 365), ("GB", 2018): (269, 365), ("NI", 2017): (191, 365), ("NI", 2018): (269, 365)}
    for year in range(2015, 2028):
        for seed in (1, 2):
            d = draw(year, 90, seed, young=True)
            x = {k: {"uc_young_adult_housing_costs_excluded": True} for k in d[1]}
            a, b = sim(d, year), sim(d, year, x)
            ea, eb = a.calculate("uc_housing_costs_element", year), b.calculate("uc_housing_costs_element", year)
            for k, (bu, v0, v1) in enumerate(zip(d[1], ea, eb)):
                hh = d[2][bu.split("f")[0]]
                nat = "NI" if hh["region"] == "NORTHERN_IRELAND" else "GB"
                ad = [d[0][m]["age"] for m in d[1][bu]["members"] if "a" in m[2:]]
                kid = any("c" in m[2:] for m in d[1][bu]["members"])
                hit = len([q for q in ad if q >= 18]) == 1 and 18 <= max(ad) < 22 and not kid
                o, t = excl.get((nat, year), (0, 365)) if hit else (0, 365)
                want = v0 * (1 - o / t)
                n += 1
                if v0 > 0 and v1 < v0:
                    kinds.setdefault((year, nat, len(ad)), []).append(v0 - v1)
                if abs(want - v1) > 0.05:
                    bad.append(f"{year} {nat} ages {ad} kid {kid} {v0:.0f}->{v1:.0f} want {want:.0f}")
            for v in OUT + ["benefit_cap_reduction", "uc_work_allowance"]:
                if v not in SYS.variables:
                    continue
                da = np.asarray(b.calculate(v, year)) - np.asarray(a.calculate(v, year))
                if np.any(np.abs(da) > 0.05):
                    q = moved.setdefault(v, [0, 0.0, 0.0])
                    q[0] += int((np.abs(da) > 0.05).sum()); q[1] = min(q[1], float(da.min())); q[2] = max(q[2], float(da.max()))
    rows.append(f"YNG {n} families, {len(bad)} off: " + "; ".join(bad[:8]))
    rows += [f"YNG cut {k}: {len(v)} max {max(v):.2f}" for k, v in kinds.items()]
    rows += [f"MOVES {k}: n {v[0]} min {v[1]:.2f} max {v[2]:.2f}" for k, v in moved.items()]
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


@pytest.mark.skipif("foster_parent_work_agreed_for_free_hours" not in HAS, reason="main")
def test_foster():
    rows, off, moved, tot = [], {}, {}, {}
    for year in range(2015, 2028):
        for seed in (1, 2):
            d = draw(year, 90, seed, foster=True)
            x = {k: {"foster_parent_work_agreed_for_free_hours": True} for k, v in d[0].items() if v.get("is_looked_after_by_local_authority")}
            a, b = sim(d, year), sim(d, year, x)
            pa, pb = a.calculate("extended_childcare_entitlement_per_child", year), b.calculate("extended_childcare_entitlement_per_child", year)
            names = list(d[0])
            ani = b.calculate("adjusted_net_income", year)
            wc = b.calculate("extended_childcare_entitlement_work_condition", year)
            for bu, g in d[1].items():
                mem = g["members"]
                ad = [m for m in mem if "a" in m[2:]]
                fk = [m for m in mem if m in x]
                own = [m for m in mem if m not in x and m not in ad]
                eng = d[2][bu.split("f")[0]]["region"] in ("LONDON", "NORTH_EAST")
                ix = names.index
                got_f = sum(pb[ix(m)] for m in fk)
                got_o, was_o = sum(pb[ix(m)] for m in own), sum(pa[ix(m)] for m in own)
                q = tot.setdefault(year, [0, 0, 0, 0.0])
                q[0] += 1
                q[1] += got_f > 0
                q[2] += abs(got_o - was_o) > 0.01
                q[3] = max(q[3], float(max([pb[ix(m)] for m in fk] or [0])))
                if got_f > 0 and (not eng or year < 2018 or ani[ix(ad[0])] > 100_000):
                    off.setdefault("foster paid against the law", []).append(f"{year}{bu}")
                if got_f > 0 and len(ad) == 2 and not wc[ix(ad[1])] and "uc_limited_capability_for_WRA" not in d[0][ad[1]]:
                    off.setdefault("paid, partner fails", []).append(f"{year}{bu} {d[0][ad[1]]}")
            for v in OUT:
                da = np.asarray(b.calculate(v, year)) - np.asarray(a.calculate(v, year))
                if np.any(np.abs(da) > 0.05):
                    q = moved.setdefault(v, [0, 0.0, 0.0])
                    q[0] += int((np.abs(da) > 0.05).sum()); q[1] = min(q[1], float(da.min())); q[2] = max(q[2], float(da.max()))
    rows += [f"FOS {y}: families {q[0]} with foster hours {q[1]} own child changed {q[2]} top {q[3]:.2f}" for y, q in tot.items()]
    rows += [f"OFF {k}: {len(v)} {v[:3]}" for k, v in off.items()]
    rows += [f"MOVES {k}: n {v[0]} min {v[1]:.2f} max {v[2]:.2f}" for k, v in moved.items()]

    def home(year, pay, partner=None, own=True, agreed=True, extra=None):
        people = {"carer": {"age": 38, "employment_income": pay, "is_parent": True}}
        if partner is not None:
            people["partner"] = {"age": 35, "employment_income": partner, "is_parent": True, **(extra or {})}
        people["foster"] = {"age": 3, "date_of_birth": (year - 3) * 10000 + 115, "is_looked_after_by_local_authority": True, "foster_parent_work_agreed_for_free_hours": agreed}
        if own:
            people["own"] = {"age": 3, "date_of_birth": (year - 3) * 10000 + 120}
        s = sim((people, {"b": {"members": list(people)}}, {"h": {"members": list(people), "region": "LONDON"}}), year)
        v = dict(zip(people, s.calculate("extended_childcare_entitlement_per_child", year)))
        return f"{v['foster']:.2f}/{v.get('own', 0):.2f}"

    for year in (2019, 2023, 2026):
        rows.append(f"HOMES {year} foster/own: carer 1000 {home(year, 1000)}; carer 0 {home(year, 0)}; carer 30000 {home(year, 30000)}; 30000+partner 1000 {home(year, 30000, 1000)}; 1000+30000 {home(year, 1000, 30000)}; 0+30000 not agreed {home(year, 0, 30000, agreed=False)}; 30000+0 LCWRA {home(year, 30000, 0, extra={'uc_limited_capability_for_WRA': True})}; 100001 {home(year, 100001)}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
