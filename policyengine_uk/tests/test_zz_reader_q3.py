"""Throwaway: made-up homes against the statute's own steps."""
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


def tax5(year, homes, pa, held):
    s = simulate(year, homes, True, dict(held, personal_allowance=pa), zero=("personal_pension_contributions",))
    return np.maximum(0, val(s, "income_tax_pre_charges", year) - np.maximum(0, val(s, "income_tax_reductions", year))) + np.maximum(0, val(s, "capital_gains_tax", year))


def law(year, homes, base):
    """ITA 2007 s. 423: cut the allowance until the tax covers the gift. s. 424: charge the rest."""
    A = np.maximum(0, np.array([d["gift_aid"] for h in homes for u in h["units"] for d in u])) * 0.25
    held = {k: base[k] > 0 for k in ("makes_marriage_allowance_election", "uses_property_allowance")}
    pa = base["personal_allowance"].copy()
    f0 = tax5(year, homes, pa, held) - A
    short = f0 < -0.005
    fh = tax5(year, homes, np.where(short, 0, pa), held) - A
    full = short & (fh <= 0)
    x = np.where(full, pa, 0.0)
    solve = short & ~full
    lo, hi, fl = np.zeros_like(pa), pa.copy(), f0.copy()
    for k in range(16):
        if not solve.any():
            break
        chord = np.where(fh != fl, lo - fl * (hi - lo) / np.where(fh != fl, fh - fl, 1), (lo + hi) / 2)
        mid = np.clip((lo + hi) / 2 if k % 3 == 2 else chord, lo, hi)
        x = np.where(solve, mid, x)
        fm = tax5(year, homes, pa - x, held) - A
        up = fm < 0
        lo, fl = np.where(solve & up, mid, lo), np.where(solve & up, fm, fl)
        hi, fh = np.where(solve & ~up, mid, hi), np.where(solve & ~up, fm, fh)
        solve = solve & (np.abs(fm) >= 0.004)
    left = np.where(short, np.maximum(0, A - tax5(year, homes, pa - x, held)), 0)
    o = outputs(simulate(year, homes, True, dict(held, personal_allowance=pa - x)), year)
    o.update(x=x, left=left, short=np.where(short, -f0, 0))
    return o


def clean(o):
    return {k: [round(float(x), 2) for x in v] for k, v in o.items()}


def emit(tag, data):
    text = base64.b64encode(zlib.compress(json.dumps(data).encode(), 9)).decode()
    return "\n".join(f"ZZ|{tag}|{i // 15000}|{text[i:i + 15000]}|" for i in range(0, len(text), 15000))


@pytest.mark.parametrize("year", list(range(2015, 2031)))
def test_zz(year):
    homes = draw(year)
    head = "gift_aid_charge" in CountryTaxBenefitSystem().variables
    t = time.time()
    own = outputs(simulate(year, homes), year)
    data = dict(year=year, head=head, secs=round(time.time() - t, 1), own=clean(own))
    if False:
        data["main"] = clean(outputs(simulate(year, homes, True), year))
        data["law"] = clean(law(year, homes, own))
    pytest.fail(emit(year, data), pytrace=False)
