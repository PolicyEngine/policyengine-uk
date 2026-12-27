"""Throwaway table for a review: not for merging."""
import base64, hashlib, json, random, zlib
import numpy as np
import pytest
from policyengine_core.parameters import ParameterNode
from policyengine_core.reforms import Reform
from policyengine_uk import CountryTaxBenefitSystem, Simulation

V = CountryTaxBenefitSystem().variables
CAP = [v for v in ("uc_assessable_capital", "housing_benefit_assessable_capital", "income_support_assessable_capital", "pension_credit_assessable_capital",
                   "jsa_income_assessable_capital", "esa_income_assessable_capital") if v in V]
AWARD = ["universal_credit", "pension_credit", "household_net_income"]
NAMES = ["cash_isa", "stocks_and_shares_isa", "lifetime_isa_countable_capital", "cash_isa_countable_capital", "stocks_and_shares_isa_countable_capital",
         "share_like_capital", "share_like_capital_with_sale_expenses", "share_like_capital_without_sale_expenses", "cash_isa_balance",
         "household_uc_reported_financial_capital", "household_uc_pool_company_holdings"]


def switch(name, how, start="2015-01-01"):
    class Abolish(Reform):
        def apply(self):
            self.parameters.gov.add_child("abolitions", ParameterNode("gov.abolitions", data={name: {"values": {"0000-01-01": False, start: True}}}))

    class Neutralize(Reform):
        def apply(self):
            self.neutralize_variable(name)

    return {"a": Abolish, "n": Neutralize}[how]


def P(age, **k):
    return {**dict(age=age, cash_isa_balance=0.0, stocks_and_shares_isa_balance=0.0, lifetime_isa_balance=0.0, employment_income=0.0), **k}


def H(*fams, reg="LONDON", ten="RENT_PRIVATELY", rent=9000.0, b=None, **h):
    return dict(f=[(f, b or {}) for f in fams], h=dict(region=reg, tenure_type=ten, rent=rent, council_tax=1400.0, savings=h.pop("savings", 0.0),
                directly_held_shares=h.pop("shares", 0.0), unit_and_investment_trusts=h.pop("trusts", 0.0), corporate_wealth=h.pop("corp", 0.0)), x=h)


def homes():
    r = random.Random(3618)
    out = [H([P(50, cash_isa_balance=30000.0)]), H([P(50, stocks_and_shares_isa_balance=30000.0)]), H([P(50, lifetime_isa_balance=30000.0)]), H([P(50)], trusts=30000.0),
           H([P(50, cash_isa_balance=16000.0)]), H([P(50, cash_isa_balance=16000.01)]), H([P(50, cash_isa_balance=5000.0)], savings=11000.5), H([P(70, cash_isa_balance=30000.0)]),
           H([P(50, cash_isa_balance=9000.0), P(48, stocks_and_shares_isa_balance=9000.0), P(8, cash_isa_balance=4000.0)], reg="WALES"),
           H([P(50, cash_isa_balance=20000.0)], [P(24, employment_income=9000.0)], reg="SCOTLAND"), H([P(50, lifetime_isa_balance=1000.37)], shares=20000.0, trusts=333.33),
           H([P(50, stocks_and_shares_isa_balance=7000.0)], shares=8000.0, corp=15000.0), H([P(50, cash_isa_balance=20000.0)], reg="NORTHERN_IRELAND"),
           H([P(50, cash_isa_balance=20000.0)], b={"benunit_reported_capital": 3000.0}), H([P(50, cash_isa_balance=-500.0)], savings=7000.0)]
    for _ in range(105):
        m = lambda p, xs: float(r.choice(xs)) + r.choice([0, 0, 0.37]) if r.random() < p else 0.0
        fams = []
        for _f in range(r.choice([1, 1, 1, 2])):
            fam = [P(r.choice([19, 30, 45, 59, 60, 67, 70, 80]), cash_isa_balance=m(.4, [500, 6000, 9000, 16000, 24000]), stocks_and_shares_isa_balance=m(.3, [1000, 8000, 17000]),
                     lifetime_isa_balance=m(.2, [4000, 12000, 26000]), employment_income=float(r.choice([0, 0, 6000, 15000]))) for _a in range(r.choice([1, 1, 2]))]
            fam += [P(r.choice([3, 9]), cash_isa_balance=m(.2, [2000, 18000])) for _k in range(r.choice([0, 0, 1, 2]))]
            fams.append(fam)
        ten = r.choice(["RENT_PRIVATELY", "RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"])
        out.append(H(*fams, reg=r.choice(["LONDON", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]), ten=ten, rent=8000.0 if "RENT" in ten else 0.0,
                     savings=m(.4, [1000, 6000, 10000, 16000]), shares=m(.2, [3000, 11000]), trusts=m(.2, [2000, 9000]), corp=m(.1, [5000, 40000])))
    return out


def sim(year, hs, reform=None):
    pe, be, hh = {}, {}, {}
    for h, home in enumerate(hs):
        hm = []
        for f, (fam, ben) in enumerate(home["f"]):
            ns = [f"p{h}_{f}_{i}" for i in range(len(fam))]
            for n, p in zip(ns, fam):
                pe[n] = {k: {year: v} for k, v in p.items()}
            be[f"b{h}_{f}"] = {"members": ns, "would_claim_uc": {year: True}, "would_claim_pc": {year: True}, **{k: {year: v} for k, v in ben.items()}}
            hm += ns
        hh[f"h{h}"] = {"members": hm, **{k: {year: v} for k, v in {**home["h"], **home["x"]}.items()}}
    for b in be.values():
        for k in [k for k in b if k != "members" and k not in V]:
            del b[k]
    s = {"people": pe, "benunits": be, "households": hh}
    return Simulation(situation=s, reform=reform) if reform else Simulation(situation=s)


def res(s, y):
    return {v: [round(float(x), 2) for x in np.asarray(s.calculate(v, y, map_to="household"), float)] for v in CAP + AWARD}


@pytest.mark.parametrize("part", range(5))
def test_table(part):
    hs, out = homes(), {}
    if part == 4:
        z4 = [H([P(50, cash_isa_balance=c)], [P(45, benunit_x=1.0)], savings=s, shares=q, reg=g) for c in (0.0, 9000.0) for s in (12000.0, 30000.0) for q in (0.0, 5000.0) for g in ("LONDON", "WALES")]
        for i, h in enumerate(z4):
            h["f"][1][0][0].pop("benunit_x")
            h["f"][1] = (h["f"][1][0], {"benunit_reported_capital": [4000.0, 11000.0][i % 2]})
        for n in ["household_uc_reported_financial_capital", "household_uc_pool_company_holdings", "share_like_capital", "cash_isa", "lifetime_isa_countable_capital"]:
            for how in "an":
                out[f"{n}|{how}|2025"] = res(sim(2025, z4, switch(n, how)), 2025)
        out["base|2025"] = res(sim(2025, z4), 2025)
    elif part == 3:
        out["none"] = {y: res(sim(y, hs), y) for y in (2016, 2025, 2028)}
        out["late"] = {n: res(sim(2025, hs, switch(n, "a", "2028-01-01")), 2025) for n in NAMES[:4]}
        out["other"] = res(sim(2028, hs, switch("child_benefit_respective_amount" if "child_benefit_respective_amount" in V else "winter_fuel_payment", "a")), 2028)
        tot = [H([P(50)], cash_isa=30000.0), H([P(50, cash_isa_balance=10000.0)], cash_isa=30000.0), H([P(50)], stocks_and_shares_isa=30000.0)]
        for h in tot:
            for p in h["f"][0][0]:
                if not p["cash_isa_balance"]:
                    del p["cash_isa_balance"]
        out["totals"] = {f"{n}-{how}": res(sim(2025, [h], switch(n, how) if n else None), 2025) | {"i": i} for i, h in enumerate(tot) for n in ("", "cash_isa", "stocks_and_shares_isa") for how in ("a", "n") if n or how == "a" for n in [n]} if False else {
            f"{i}-{n}-{how}": res(sim(2025, [h], switch(n, how) if n else None), 2025) for i, h in enumerate(tot) for n, how in (("", ""), ("cash_isa", "a"), ("cash_isa", "n"), ("stocks_and_shares_isa", "a"), ("stocks_and_shares_isa", "n"))}
    else:
        for n in NAMES[part::3]:
            for how in "an":
                for y in (2025,) if n not in NAMES[:3] else (2018, 2025):
                    out[f"{n}|{how}|{y}"] = res(sim(y, hs, switch(n, how)), y)
        for y in (2018, 2025):
            out[f"base|{y}"] = res(sim(y, hs), y)
    z = base64.b64encode(zlib.compress(json.dumps(out, separators=(",", ":")).encode(), 9)).decode()
    pytest.fail(f"PART{part} " + hashlib.md5(z.encode()).hexdigest() + "\n" + "\n".join(f"ZZ{part}{i:03d} {z[k:k+385]}" for i, k in enumerate(range(0, len(z), 385))), pytrace=False)
