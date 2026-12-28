"""Throwaway: made-up homes for one year; every stored value is hashed. usage: zz_mine.py YEAR PART PARTS REFORM MODE"""
import hashlib, json, sys, time
from pathlib import Path

import numpy as np
import policyengine_uk
from policyengine_uk import Simulation

HOMES = 84
REG = ["LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "SCOTLAND", "WALES"]
PA = {2015: 10600, 2016: 11000, 2017: 11500, 2018: 11850, 2019: 12500, 2020: 12500}


def draw(year):
    rng = np.random.default_rng([981, year])
    U = lambda a, b: round(float(rng.uniform(a, b)), 2)
    P = lambda p: rng.random() < p
    C = lambda *x: x[int(rng.integers(len(x)))]
    pa = PA.get(year, 12570)
    homes = []
    for h in range(HOMES):
        kind = ["couple", "landlords", "savers", "mixed", "pension", "gains", "two"][h % 7]
        units = []
        for u in range(2 if kind == "two" else 1):
            def adult(first):
                age = {"pension": C(68, 74, 83), "savers": C(45, 70)}.get(kind, C(23, 35, 48, 62))
                f = dict(age=age, gift_aid=0.0, donor=P(0.9 if first else 0.45))
                f["aim"] = C("below", "at", "above", "between", "low", "low", "free")
                if kind == "couple":
                    f["employment_income"] = pa + U(-1500, 3500) if first else C(U(0, pa), pa - U(0, 1300), pa + U(0, 1300))
                elif kind == "pension":
                    f["state_pension_reported"] = U(5000, 11000)
                    f["private_pension_income"] = C(0.0, U(100, 4000), U(4000, 16000))
                    if P(0.3): f["employment_income"] = U(200, 6000)
                    if P(0.4): f["married_couples_allowance"] = C(3000.0, 10000.0, U(1000, 9000))
                else:
                    f["employment_income"] = C(0.0, U(0, pa), pa + U(-200, 4000), U(15000, 45000), U(45000, 130000))
                if kind in ("savers", "mixed") and P(0.8):
                    f["dividend_income"] = C(U(10, 1200), U(1000, pa), U(8000, 40000))
                if kind in ("savers", "mixed") and P(0.7):
                    f["savings_interest_income"] = C(U(10, 1100), U(1000, 7000), U(7000, 20000))
                if kind in ("landlords", "two", "mixed") and P(0.75):
                    r = C(U(200, 1000), U(1001, 2600), U(2600, 14000))
                    f["property_income"] = f["property_rental_income"] = r
                    f["property_finance_costs"] = C(0.0, U(50, 900), round(r * U(0.4, 1.1), 2))
                if kind in ("mixed", "two") and P(0.35):
                    f["self_employment_income"] = C(U(300, pa), U(pa, 30000), -1500.0)
                if kind == "gains" or P(0.1):
                    f["capital_gains_before_response"] = C(U(1000, 12000), U(10000, 60000))
                if P(0.4):
                    f["personal_pension_contributions"] = C(U(10, 300), U(300, 3600), U(3000, 9000))
                if P(0.12): f["employee_pension_contributions"] = U(50, 2000)
                if P(0.07): f["blind_persons_allowance"] = 2500.0
                if P(0.07): f["charitable_investment_gifts"] = U(50, 3000)
                if P(0.07): f["other_deductions"] = U(50, 3000)
                if P(0.05): f["other_tax_credits"] = U(10, 600)
                if P(0.04): f["covenanted_payments"] = U(10, 900)
                f["gross_gift_factor"] = rng.random()
                return f
            unit = [adult(True)]
            pair = kind == "couple" or P(0.65)
            if pair: unit.append(adult(False))
            if P(0.3): unit.append(dict(age=C(1, 6, 15)))
            if P(0.5): unit[:2] = unit[:2][::-1] if pair else unit[:2]
            units.append((unit, pair and P(0.93)))
        homes.append(dict(units=units, region=C(*REG), rent=C(0.0, U(3000, 11000)), council_tax=U(900, 2400)))
    return homes


def build(year, homes, reform, gifts=None):
    P, B, H, i = {}, {}, {}, 0
    skip = {"donor", "aim", "gross_gift_factor"}
    keys = {k for home in homes for unit, _ in home["units"] for d in unit for k in d} - skip
    for h, home in enumerate(homes):
        members = []
        for u, (unit, married) in enumerate(home["units"]):
            ids = []
            for d in unit:
                f = {k: 0.0 for k in keys} | {k: v for k, v in d.items() if k not in skip}
                if gifts is not None: f["gift_aid"] = float(gifts[i])
                P[f"p{i}"] = {k: {year: v} for k, v in f.items()}
                ids.append(f"p{i}"); i += 1
            B[f"b{h}_{u}"] = dict(members=ids, is_married={year: married}, would_claim_uc={year: h % 2 == 0})
            members += ids
        H[f"h{h}"] = dict(members=members, region={year: home["region"]}, rent={year: home["rent"]}, council_tax={year: home["council_tax"]},
                          tenure_type={year: "RENT_FROM_COUNCIL" if home["rent"] else "OWNED_OUTRIGHT"})
    return Simulation(situation=dict(people=P, benunits=B, households=H), reform=REFORMS[reform](year))


def neutral(year):
    from policyengine_core.reforms import Reform

    class R(Reform):
        def apply(self):
            self.neutralize_variable("capital_gains_tax")
    return R


span = lambda y: f"{y}-01-01.{y + 1}-12-31"
REFORMS = {
    "none": lambda y: None,
    "rate": lambda y: {"gov.hmrc.income_tax.rates.uk[0].rate": {span(y): 0.23}},
    "pa": lambda y: {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {span(y): 9000}},
    "ma": lambda y: {"gov.hmrc.income_tax.allowances.marriage_allowance.max": {span(y): 0.25}},
    "nocgt": neutral,
}


def gifts_for(year, homes, reform):
    """Gifts set a penny either side of what the tax without a gift covers, or in reach of the £250 that an election moves."""
    s = build(year, homes, reform, gifts=np.zeros(sum(len(u) for x in homes for u, _ in x["units"])))
    tax = np.asarray(s.calculate("income_tax_before_winter_fuel_payment_charge", year), dtype=float) + np.asarray(s.calculate("capital_gains_tax", year), dtype=float)
    rate = float(s.tax_benefit_system.parameters(f"{year}-06-01").gov.hmrc.income_tax.rates.uk.rates[0])
    covered = np.round(tax * (1 - rate) / rate, 2)
    out = []
    people = [d for x in homes for u, _ in x["units"] for d in u]
    for d, c in zip(people, covered):
        r = d.get("gross_gift_factor", 0)
        g = {"below": c - 0.01, "at": c, "above": c + 0.01, "between": c + 1008 * (2 * r - 1), "low": 20 + 2500 * r, "free": c * r}.get(d.get("aim"), 0)
        out.append(max(0.0, round(g, 2)) if d.get("donor") else 0.0)
    return np.array(out)


def bits(sim):
    held = {}
    for population in sim.populations.values():
        for name, holder in sorted(population._holders.items()):
            for key, a in sorted(holder._memory_storage._arrays.items()):
                a = np.asarray(a)
                held[f"{name}|{key}"] = hashlib.sha256(repr((a.dtype.str, a.shape)).encode() + a.tobytes()).hexdigest()[:12]
    return held


if __name__ == "__main__":
    year, part, parts, reform, mode = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5]
    sys.setrecursionlimit(5000)
    t = time.time()
    homes = draw(year)[part::parts]
    gifts = gifts_for(year, homes, reform)
    s = build(year, homes, reform, gifts)
    want = ["household_net_income", "income_tax", "gift_aid_charge", "gov_balance"] if mode != "short" else ["income_tax", "gift_aid_charge", "household_net_income"]
    if mode == "choice": want = ["makes_marriage_allowance_election", "uses_property_allowance"] + want
    got = {v: [float(x) for x in np.asarray(s.calculate(v, year))] for v in want}
    c = np.asarray(s.calculate("gift_aid_charge", year)) > 0
    home = s.populations["household"]
    note = dict(tree=Path(policyengine_uk.__file__).parents[1].name, homes=len(homes), donors=int((gifts > 0).sum()), charged_homes=int(home.any(c).sum()),
                elect=int(np.asarray(s.calculate("makes_marriage_allowance_election", year)).sum()), allowance=int(np.asarray(s.calculate("uses_property_allowance", year)).sum()),
                tiny=int(((np.asarray(s.calculate("gift_aid_charge", year)) > 0) & (np.asarray(s.calculate("gift_aid_charge", year)) < 0.05)).sum()), secs=round(time.time() - t))
    print("RESULT" + json.dumps(dict(note=note, got=got, bits=bits(s))))
