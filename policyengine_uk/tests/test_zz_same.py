"""Throwaway: the same made-up homes in two versions."""
import base64, json, time, zlib
import numpy as np
import pytest
from policyengine_core.reforms import Reform
from policyengine_uk import CountryTaxBenefitSystem, Simulation

N = 84
P = ["age", "employment_income", "self_employment_income", "private_pension_income",
     "state_pension", "property_income", "property_rental_income", "property_finance_costs",
     "savings_interest_income", "dividend_income", "capital_gains", "gift_aid",
     "personal_pension_contributions", "uc_is_in_startup_period"]
REG = ["LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
OUT_P = ["income_tax", "personal_allowance", "makes_marriage_allowance_election", "uses_property_allowance"]
OUT_B = ["universal_credit", "pension_credit", "housing_benefit"]


def draw(year):
    rng = np.random.default_rng(712600 + year)
    r2 = lambda a, b: round(float(rng.uniform(a, b)), 2)
    pick = lambda xs, p=None: xs[int(rng.choice(len(xs), p=p))]
    pa = {2015: 10600, 2016: 11000, 2017: 11500, 2018: 11850, 2019: 12500, 2020: 12500}.get(year, 12570)
    homes = []

    def gift():
        k = rng.random()
        if k < 0.12: return 0.0
        if k < 0.62: return r2(20, 400)
        if k < 0.92: return r2(400, 3000)
        if k < 0.96: return -r2(10, 500)
        return r2(3000, 9000)

    def adult(age, **f):
        d = dict.fromkeys(P, 0.0)
        d["uc_is_in_startup_period"] = False
        d.update(age=age)
        d.update(f)
        return d

    wage = lambda: pick([0.0, float(pa), pa + 1000.0, r2(3000, 12500), r2(12500, 20000), r2(20000, 60000)], [.12, .08, .08, .3, .27, .15])
    profit = lambda: pick([-2000.0, float(pa), r2(2000, 12000), r2(12000, 25000)], [.1, .15, .45, .3])
    kids = lambda n: [adult(float(pick([1, 4, 8, 13]))) for _ in range(n)]
    maybe = lambda p, v: v if rng.random() < p else 0.0
    for h in range(N):
        kind = ["single", "couple", "family", "lone", "pensioner", "pcouple", "trader", "tfamily",
                "two", "landlord", "saver", "student"][h % 12]
        rent = maybe(.55, r2(4000, 11000))
        div = 0.0 if year == 2015 else maybe(.3, r2(100, 4000))
        married = [False]
        if kind == "single":
            units = [[adult(35, employment_income=wage(), gift_aid=gift())]]
        elif kind == "couple":
            units = [[adult(44, employment_income=wage(), gift_aid=gift()), adult(42, employment_income=wage(), gift_aid=maybe(.3, gift()))]]
            married = [True]
        elif kind == "family":
            units = [[adult(38, employment_income=wage(), gift_aid=gift()), adult(36, employment_income=wage())] + kids(int(rng.integers(1, 4)))]
            married = [bool(rng.random() < .8)]
        elif kind == "lone":
            units = [[adult(33, employment_income=wage(), gift_aid=gift())] + kids(int(rng.integers(1, 3)))]
        elif kind == "pensioner":
            units = [[adult(74, state_pension=r2(4000, 12500), private_pension_income=pick([0.0, r2(200, 6000), r2(6000, 20000)], [.4, .4, .2]), gift_aid=gift(),
                            savings_interest_income=maybe(.5, r2(10, 3000)), employment_income=maybe(.15, r2(200, 4000)))]]
        elif kind == "pcouple":
            units = [[adult(75, state_pension=r2(5000, 12500), private_pension_income=maybe(.5, r2(200, 9000)), gift_aid=gift()),
                      adult(72, state_pension=r2(2000, 9000), private_pension_income=maybe(.5, r2(100, 4000)), gift_aid=maybe(.3, gift()), dividend_income=div)]]
            married = [True]
        elif kind == "trader":
            units = [[adult(41, self_employment_income=profit(), gift_aid=gift(), uc_is_in_startup_period=bool(rng.random() < .3), employment_income=maybe(.3, r2(1000, 11000)))]]
        elif kind == "tfamily":
            units = [[adult(39, self_employment_income=profit(), gift_aid=gift()), adult(37, employment_income=maybe(.5, wage()))] + kids(int(rng.integers(1, 3)))]
            married = [True]
        elif kind == "two":
            units = [[adult(55, employment_income=wage(), gift_aid=gift()), adult(54, employment_income=wage())], [adult(24, employment_income=wage(), gift_aid=maybe(.5, gift()))]]
            married = [True, False]
        elif kind == "landlord":
            r = r2(300, 14000)
            units = [[adult(58, property_income=r, property_rental_income=r, property_finance_costs=maybe(.5, r2(100, 6000)), employment_income=maybe(.5, wage()), gift_aid=gift(),
                            capital_gains=maybe(.2, r2(1000, 20000))), adult(57, employment_income=wage())]]
            married = [True]
        elif kind == "saver":
            units = [[adult(50, employment_income=wage(), personal_pension_contributions=r2(200, 3000), gift_aid=gift(), savings_interest_income=maybe(.5, r2(100, 9000))),
                      adult(50, employment_income=wage(), personal_pension_contributions=maybe(.5, r2(200, 3000)))]]
            married = [True]
        else:
            units = [[adult(20, employment_income=maybe(.6, r2(1000, 9000)), gift_aid=gift())]]
        homes.append(dict(kind=kind, region=pick(REG, [.3, .2, .15, .2, .15]), units=units, married=married, rent=rent))
    return homes


class off(Reform):
    def apply(self):
        self.neutralize_variable("gift_aid_charge")


def simulate(year, homes, neutral=False, extra=None, zero=()):
    people, units, places = {}, {}, {}
    i = 0
    for h, home in enumerate(homes):
        members = []
        for u, unit in enumerate(home["units"]):
            names = []
            for d in unit:
                name = f"p{i}"
                facts = {k: {year: (0.0 if k in zero else v)} for k, v in d.items()}
                for k, arr in (extra or {}).items():
                    facts[k] = {year: arr[i].item()}
                people[name] = facts
                names.append(name)
                i += 1
            old = unit[0]["age"] >= 70
            units[f"b{h}_{u}"] = dict(members=names, is_married={year: home["married"][u]}, would_claim_uc={year: not old},
                                      would_claim_housing_benefit={year: old}, would_claim_pc={year: old})
            members += names
        places[f"h{h}"] = dict(members=members, region={year: home["region"]}, rent={year: home["rent"]}, council_tax={year: 1400.0},
                               tenure_type={year: "RENT_FROM_COUNCIL" if home["rent"] else "OWNED_OUTRIGHT"})
    return Simulation(situation=dict(people=people, benunits=units, households=places), reform=off if neutral else None)


def val(sim, name, year):
    return np.asarray(sim.calculate(name, year), dtype=float)


def outputs(sim, year):
    o = {v: val(sim, v, year) for v in OUT_P + OUT_B + ["household_net_income"]}
    for v in ("council_tax_reduction", "council_tax_benefit"):
        o[v] = np.asarray(sim.calculate(v, year, map_to="household"), dtype=float)
    return o


@pytest.mark.parametrize("year", [2015, 2019, 2021, 2026, 2028])
def test_same(year):
    homes = draw(year)
    n = [sum(len(u) for u in h["units"]) for h in homes]
    b = [len(h["units"]) for h in homes]
    lines = []
    for tag, neutral in (("own", False), ("off", True)):
        sim = simulate(year, homes, neutral)
        o = outputs(sim, year)
        o["gift_aid_charge"] = val(sim, "gift_aid_charge", year)
        o["household_tax"] = val(sim, "household_tax", year)
        o["household_benefits"] = val(sim, "household_benefits", year)
        parts = {}
        for k, v in o.items():
            v = np.round(v, 2) + 0.0
            split = n if len(v) == sum(n) and k in OUT_P + ["gift_aid_charge"] else b if k in OUT_B else [1] * len(homes)
            parts[k] = np.split(v, np.cumsum(split)[:-1])
        codes = [f"{zlib.crc32(repr([(k, p[h].tolist()) for k, p in parts.items()]).encode()) & 0xffffff:06x}" for h in range(len(homes))]
        t = " ".join(codes)
        lines += [f"SAME|{year}|{tag}|{i // 350:02d}|{t[i:i + 350]}|" for i in range(0, len(t), 350)]
        if tag == "own":
            c = np.split(o["gift_aid_charge"], np.cumsum(n)[:-1])
            lines.append(f"SAME|{year}|charged|{sum((x > 0).any() for x in c)} of {len(homes)}, {float(o['gift_aid_charge'].sum()):.2f}")
    pytest.fail("\n".join(lines), pytrace=False)
