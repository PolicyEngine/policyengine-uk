"""Throwaway reader's test: prints a table and fails on purpose. Not for merging."""

import base64
import lzma
import warnings

import numpy as np
import pytest

from policyengine_uk import Simulation

warnings.filterwarnings("ignore")
LOC = [("LONDON", "MERTON"), ("NORTH_EAST", None), ("SOUTH_EAST", "OXFORD"), ("LONDON", "WESTMINSTER"), ("WALES", "CARDIFF"), ("SCOTLAND", "GLASGOW_CITY"), ("NORTHERN_IRELAND", "BELFAST")]
INC = ["housing_benefit_applicable_income", "income_support_applicable_income", "pension_credit_income", "council_tax_reduction_applicable_income", "council_tax_reduction_working_age_applicable_income"]
OUT = INC + ["housing_benefit", "income_support", "pension_credit", "council_tax_benefit", "household_net_income", "income_tax"]
KINDS = ["none", "trust_all", "trust_part", "wpa", "scs", "wpa+trust"]


def draw(year, n, seed):
    r = np.random.default_rng(seed * 100 + year)
    pick = lambda *a: a[int(r.integers(0, len(a)))]
    ppl, bus, hhs = {}, {}, {}
    for h in range(n):
        region, la = LOC[int(r.integers(0, len(LOC)))]
        names = []
        for f in range(1 + int(r.random() < 0.25)):
            mem = []
            kind = KINDS[int(r.integers(0, len(KINDS)))]
            for a in range(1 + int(r.random() < 0.5)):
                k = f"h{h}f{f}a{a}"
                p = {"age": int(pick(25, 45, 60, 64, 68, 72, 85)), "is_claimant_or_partner": True}
                if p["age"] >= 68:
                    p["state_pension_reported"] = float(pick(0, 9000, 11973, 14500))
                p["private_pension_income"] = float(pick(0, 0, 3000, 12570, 15570))
                p["employment_income"] = float(pick(0, 0, 260, 900, 12570, 16000, 24000))
                p["self_employment_income"] = float(pick(0, 0, 0, -3000, 5000, 14000))
                p["property_income"] = float(pick(0, 0, 0, 4000, 13000))
                p["savings_interest_income"] = float(pick(0, 0, 500, 7000))
                p["dividend_income"] = float(pick(0, 0, 0, 3000))
                p["pension_contributions"] = float(pick(0, 0, 1000))
                p["weekly_hours"] = 20.0 if p["employment_income"] > 900 else 0.0
                if r.random() < 0.15:
                    p["care_hours"] = 40.0
                    p["would_claim_carers_allowance"] = True
                if r.random() < 0.15:
                    p["miscellaneous_income"] = 300.0
                if a == 0 or r.random() < 0.3:
                    if "trust" in kind:
                        t = float(pick(500, 2000, 6000))
                        p["miscellaneous_income"] = p.get("miscellaneous_income", 0) + t
                        p["part_2_capital_income"] = t
                        p["part_2_capital_value"] = float(pick(5000, 5000, 12500))
                        p["part_2_capital_income_disregarded"] = t if kind != "trust_part" else round(t / 3, 2)
                        p["part_2_capital_income_source"] = "MISCELLANEOUS_INCOME"
                    if "wpa" in kind:
                        p["widowed_parents_allowance"] = float(pick(400, 780, 5000, 7900))
                    if kind == "scs":
                        p["scottish_carer_supplement"] = float(pick(300, 580))
                ppl[k] = p
                mem.append(k)
            for c in range(int(pick(0, 1, 2))):
                k = f"h{h}f{f}c{c}"
                ppl[k] = {"age": int(r.integers(0, 16)), "is_claimant_or_partner": False}
                mem.append(k)
            bus[f"h{h}f{f}"] = {"members": mem, "would_claim_uc": False, "claims_all_entitled_benefits": True, "would_claim_pc": bool(r.random() < 0.6), "is_married": bool(r.random() < 0.7), "_kind": kind}
            names += mem
        hhs[f"h{h}"] = {"members": names, "region": region, "tenure_type": "RENT_FROM_COUNCIL", "rent": float(pick(5000, 9000)), "council_tax": 1800.0, "savings": float(pick(0, 5000, 9000))}
        if la:
            hhs[f"h{h}"]["local_authority"] = la
    return ppl, bus, hhs


def build(d, year, reform=None, change=None):
    ppl, bus, hhs = d
    ppl = {k: (change(k, dict(v)) if change else v) for k, v in ppl.items()}
    w = lambda g: {k: {a: (b if a == "members" else {year: b}) for a, b in v.items() if a[0] != "_"} for k, v in g.items()}
    return Simulation(situation={"people": w(ppl), "benunits": w(bus), "households": w(hhs)}, **({"reform": reform} if reform else {}))


def show(tag, arrays):
    raw = lzma.compress(np.concatenate(arrays).astype(np.int32).tobytes(), preset=9)
    s = base64.b64encode(raw).decode()
    return [f"E   {tag}{i:02d}~{s[j:j + 370]}" for i, j in enumerate(range(0, len(s), 370))]


YEARS = [2015, 2017, 2019, 2021, 2023, 2025, 2026, 2028, 2030]


def test_dump():
    out = []
    for year in YEARS:
        s = build(draw(year, 40, 3), year)
        for v in OUT:
            e = s.tax_benefit_system.variables[v].entity.key
            x = s.calculate(v, year) if e != "person" else s.calculate(v, year, map_to="benunit")
            out.append(np.round(np.asarray(x, float) * 100))
    pytest.fail("\n" + "\n".join(show("D", out)), pytrace=False)


Z = {"2015-01-01.2035-12-31": 0}
NODIS = {"gov.dwp.housing_benefit.means_test.widowed_parents_allowance_disregard": Z, "gov.dwp.pension_credit.income.widowed_parents_allowance_disregard": Z, "gov.dwp.income_support.means_test.widowed_parents_allowance_disregard": Z, "gov.local_authorities.council_tax_reduction.income_disregards.widowed_parents_allowance": Z}


@pytest.mark.parametrize("group", [0, 1, 2])
def test_law(group):
    """Leaving a payment out must equal never having had it."""
    rows, tot, ex = [], {}, {}
    for year in YEARS[group::3]:
        d = draw(year, 45, 11)
        for u in d[1].values():
            for m in u["members"]:
                for k in ("care_hours", "would_claim_carers_allowance"):
                    d[0][m].pop(k, None)
        kind = {m: u["_kind"] for u in d[1].values() for m in u["members"]}
        full = build(d, year)

        def cut(limit):
            def f(k, p):
                w = p.get("widowed_parents_allowance", 0)
                if w:
                    p["widowed_parents_allowance"] = max(0, w - limit)
                p.pop("scottish_carer_supplement", None)
                if "part_2_capital_income" in p and kind[k] != "trust_part" and p["part_2_capital_value"] == 5000:
                    t = p.pop("part_2_capital_income")
                    p["miscellaneous_income"] -= t
                    p.pop("part_2_capital_income_disregarded"), p.pop("part_2_capital_value"), p.pop("part_2_capital_income_source")
                return p

            return f

        c15, c10 = (build(d, year, NODIS, cut(x)) for x in (780, 520))
        ids = list(full.populations["benunit"].ids)
        for v, o in ((INC[0], c15), (INC[1], c10), (INC[2], c10), (INC[3], c15), (INC[4], c15)):
            a, b = np.asarray(full.calculate(v, year), float), np.asarray(o.calculate(v, year), float)
            for i, u in enumerate(ids):
                kd, h = d[1][u]["_kind"], u.split("f")[0]
                if d[2][h]["region"] == "NORTHERN_IRELAND" and "wpa" in kd and v in INC[3:]:
                    continue
                if d[2][h]["region"] in ("WALES", "SCOTLAND") and "trust" in kd and v in INC[3:] and not any(d[0][m]["age"] >= 68 for m in d[1][u]["members"]):
                    continue  # these working-age schemes count trust income
                t = tot.setdefault((v, kd), [0, 0, 0.0])
                t[0] += 1
                g = a[i] - b[i]
                if abs(g) > 0.02:
                    t[1] += 1
                    t[2] = max(t[2], g, key=abs)
                    if len(ex.setdefault((v, kd), [])) < 2:
                        ex[v, kd].append(f"EX {year} {v[:22]} {kd} {d[2][h]['region']} {a[i]:.2f} v {b[i]:.2f} " + str([{q: z for q, z in d[0][m].items() if z and q not in ('is_claimant_or_partner', 'part_2_capital_income_source', 'weekly_hours')} for m in d[1][u]["members"] if d[0][m]["age"] > 16])[:270])
    rows = [f"E   LAW{group} {k[0][:30]} {k[1]} n {t[0]} off {t[1]} worst {t[2]:.2f}" for k, t in tot.items() if t[1] or k[1] == "none"]
    rows += ["E   " + x for q in list(ex.values())[:9] for x in q[:1]]
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


def test_chosen():
    rows = []
    B = dict(age=45, employment_income=16000.0, weekly_hours=20.0, is_claimant_or_partner=True)
    C = {
        "wage": [B],
        "wage+wpa5000": [{**B, "widowed_parents_allowance": 5000.0}],
        "wage+trust2000": [{**B, "miscellaneous_income": 2000.0, "part_2_capital_income": 2000.0, "part_2_capital_value": 5000.0}],
        "pen+wpa20000": [dict(age=35, widowed_parents_allowance=20000.0)],
        "wage neg trade wpa": [{**B, "self_employment_income": -9000.0, "widowed_parents_allowance": 5000.0}],
        "higher": [{**B, "employment_income": 50270.0, "widowed_parents_allowance": 5000.0}],
        "taper100k": [{**B, "employment_income": 104000.0, "widowed_parents_allowance": 5000.0}],
        "annuity": [dict(age=72, state_pension_reported=11310.0, employment_income=5000.0, private_pension_income=1000.0, part_2_capital_income=1000.0, part_2_capital_income_in_private_pension=1000.0, part_2_capital_value=5000.0)],
        "annuity-none": [dict(age=72, state_pension_reported=11310.0, employment_income=5000.0)],
    }
    for name, ps in C.items():
        for region, la in (LOC[1], LOC[5]) if name != 'pen+wpa20000' else (LOC[4],):
            s = build(({"a": ps[0], "k": {"age": 8}}, {"f": {"members": ["a", "k"], "would_claim_uc": False, "claims_all_entitled_benefits": True}}, {"h": {"members": ["a", "k"], "region": region, "rent": 9000.0, "tenure_type": "RENT_FROM_COUNCIL", "council_tax": 1800.0, **({"local_authority": la} if la else {})}}), 2026)
            rows.append(f"E   CH {name} {region} " + " ".join(f"{v[:3]}{v[-9:]}={float(s.calculate(v, 2026)[0]):.2f}" for v in [*INC, "housing_benefit_net_earnings", "income_support_net_earnings", "council_tax_reduction_net_earnings", "housing_benefit", "council_tax_benefit"]))
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
