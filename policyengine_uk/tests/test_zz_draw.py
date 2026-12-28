"""Throwaway: own homes, 2015-16 to 2030-31, against ITA 2007 ss. 414 to 425 worked out here."""
import base64, itertools, json, zlib
import numpy as np
import pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

YEARS = [2016, 2017, 2019, 2021, 2023, 2025, 2027, 2029]
N = 42
FACTS = ["age", "employment_income", "self_employment_income", "private_pension_income", "state_pension", "property_income",
         "property_rental_income", "property_finance_costs", "savings_interest_income", "dividend_income", "capital_gains", "gift_aid",
         "personal_pension_contributions"]
W, T, PP, SP, G, RAS = "employment_income", "self_employment_income", "private_pension_income", "state_pension", "gift_aid", "personal_pension_contributions"
KINDS = ["worker", "couple", "family", "lone", "pensioner", "pcouple", "pensioner_gb", "trader", "tfamily", "threegen", "landlord", "saver", "early", "gains"]


def draw(year):
    rng = np.random.default_rng(90210 + 7 * year)
    u = lambda a, b: round(float(rng.uniform(a, b)), 2)
    may = lambda p, v: v if rng.random() < p else 0.0
    pa = {2015: 10600, 2016: 11000, 2017: 11500, 2018: 11850, 2019: 12500, 2020: 12500}.get(year, 12570)
    low = lambda: [u(1000, pa), float(pa), u(pa, pa + 4000), u(pa + 4000, 45000), 0.0][int(rng.choice(5, p=[.35, .1, .3, .15, .1]))]
    gift = lambda: 0.0 if rng.random() < .08 else (u(10, 600) if rng.random() < .45 else u(600, 3500) if rng.random() < .8 else u(3500, 15000))
    sav = lambda: may(.35, u(50, 8000))
    div = lambda: 0.0 if year == 2015 else may(.25, u(50, 6000))
    ad = lambda age, **f: {**dict.fromkeys(FACTS, 0.0), "age": float(age), **f}
    kid = lambda: ad(int(rng.integers(0, 16)))
    out = []
    for h in range(N):
        k = KINDS[h % len(KINDS)]
        reg = str(rng.choice(["LONDON", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]))
        rent = may(.6, u(3500, 12000)); m = [False]
        if k == "worker": un = [[ad(29, **{W: low(), G: gift()}, savings_interest_income=sav(), dividend_income=div())]]
        elif k == "couple": un, m = [[ad(47, **{W: low(), G: gift()}), ad(46, **{W: low(), G: may(.4, gift())}, dividend_income=div())]], [True]
        elif k == "family": un, m = [[ad(36, **{W: low(), G: gift()}), ad(35, **{W: may(.6, low()), G: may(.3, gift())})] + [kid() for _ in range(int(rng.integers(1, 4)))]], [bool(rng.random() < .7)]
        elif k == "lone": un = [[ad(31, **{W: low(), G: gift()})] + [kid() for _ in range(int(rng.integers(1, 3)))]]
        elif k == "pensioner": un = [[ad(76, **{SP: u(3000, 13000), PP: may(.6, u(100, 9000)), G: gift()}, savings_interest_income=sav(), dividend_income=div())]]
        elif k == "pcouple": un, m = [[ad(78, **{SP: u(4000, 12500), PP: may(.6, u(100, 9000)), G: gift()}), ad(77, **{SP: u(2000, 9500), PP: may(.4, u(100, 5000)), G: may(.4, gift())}, savings_interest_income=sav())]], [True]
        elif k == "pensioner_gb":
            reg, rent = str(rng.choice(["LONDON", "SCOTLAND", "WALES"])), u(3500, 9000)
            un = [[ad(74, **{SP: u(8000, 12500), PP: u(500, 6000), G: gift(), W: may(.3, u(100, 5000))})]]
        elif k == "trader": un = [[ad(43, **{T: u(2000, 20000), W: may(.3, u(500, 12000)), G: gift()})]]
        elif k == "tfamily": un, m = [[ad(41, **{T: u(3000, 22000), G: gift()}), ad(40, **{W: may(.5, low()), T: may(.3, u(1000, 9000)), G: may(.3, gift())}), kid(), kid()]], [True]
        elif k == "threegen": un, m = [[ad(52, **{W: low(), G: gift()}), ad(50, **{W: low()})], [ad(23, **{W: low(), G: may(.6, gift())})], [ad(80, **{SP: u(5000, 12000), G: may(.6, gift())})]], [True, False, False]
        elif k == "landlord":
            r = u(1200, 15000); un, m = [[ad(56, **{W: may(.5, low()), G: gift()}, property_income=r, property_rental_income=r, property_finance_costs=may(.4, u(100, 5000))), ad(55, **{W: low()})]], [bool(rng.random() < .6)]
        elif k == "saver": un = [[ad(51, **{W: low(), RAS: u(100, 3500), G: gift()}, savings_interest_income=sav())]]
        elif k == "early": un = [[ad(58, **{PP: u(2000, 14000), T: may(.4, u(1500, 9000)), W: may(.3, u(500, 9000)), G: gift()})]]
        else: un, m = [[ad(49, **{W: low(), G: gift()}, capital_gains=u(1000, 16000)), ad(48, **{W: low()})]], [bool(rng.random() < .6)]
        out.append(dict(kind=k, region=reg, rent=rent, units=un, married=m))
    return out


class Off(Reform):
    def apply(self):
        self.neutralize_variable("gift_aid_charge")


def build(year, homes, off=False, extra=None):
    P, B, H, i = {}, {}, {}, 0
    for h, home in enumerate(homes):
        mem = []
        for n, unit in enumerate(home["units"]):
            ids = []
            for d in unit:
                P[f"p{i}"] = {**{k: {year: v} for k, v in d.items()}, **{k: {year: float(a[i])} for k, a in (extra or {}).items()}}
                ids.append(f"p{i}"); i += 1
            old = unit[0]["age"] >= 68
            B[f"b{h}_{n}"] = dict(members=ids, is_married={year: home["married"][n]}, would_claim_uc={year: not old}, would_claim_housing_benefit={year: old}, would_claim_pc={year: old})
            mem += ids
        H[f"h{h}"] = dict(members=mem, region={year: home["region"]}, rent={year: home["rent"]}, council_tax={year: 1500.0}, tenure_type={year: "RENT_FROM_COUNCIL" if home["rent"] else "OWNED_OUTRIGHT"})
    return Simulation(situation=dict(people=P, benunits=B, households=H), reform=Off if off else None)


def scale(s): return [(float(t), float(r)) for t, r in zip(s.thresholds, s.rates) if np.isfinite(t)]


def band(sc, lo, hi):
    """tax on the slice lo..hi of a scale of (threshold, rate)"""
    t = 0.0
    for j, (a, r) in enumerate(sc):
        b = sc[j + 1][0] if j + 1 < len(sc) else np.inf
        t += r * max(0.0, min(hi, b) - max(lo, a))
    return t


class Law:
    def __init__(self, tbs, year):
        self.y = year
        g = tbs.parameters(f"{year}-01-01").gov.hmrc.income_tax
        self.g, r, a = g, g.rates, g.allowances
        self.uk, self.sc = scale(r.uk), scale(r.scotland.rates)
        if year < 2017: self.sc = self.uk
        self.pa, self.lim = float(a.personal_allowance.amount), float(a.personal_allowance.maximum_ANI)
        self.basic = self.uk[0][1]
        self.L = [t for t, _ in self.uk[1:3]]
        f = lambda n: [float(n.basic), float(n.higher), float(n.additional)]
        self.sav, self.prop, self.psa = f(r.savings), f(r.property), f(a.personal_savings_allowance)
        self.div, self.da, self.start = [float(x) for x in r.dividends.rates[:3]], float(a.dividend_allowance), float(r.savings_starter_rate.allowance)

    def allowance(self, net, gross): return max(0.0, self.pa - max(0.0, net - gross - self.lim) / 2)

    def nonsav(self, x, scot, ext):
        """rates widen by the gross gift: ss. 10, 414(2)(b)"""
        if scot and self.y >= 2017:
            k = [(t + ext if t > 25000 else t, r) for t, r in self.sc]
        else: k = [(0.0, self.uk[0][1]), (self.L[0] + ext, self.uk[1][1]), (self.L[1] + ext, self.uk[2][1])]
        return band(k, 0, x)

    def step5(self, n, r, s, d, A, scot, ext):
        """least tax over the ways to set the allowance (s. 25(2)); n other non-savings, r rent, s interest, d dividends"""
        best = np.inf
        A = min(A, n + r + s + d)
        lo, hi = self.L[0] + ext, self.L[1] + ext
        for aS, aD, rf in [(0.0, 0.0, 0), (0.0, 0.0, 1)] + list(itertools.product({0.0, s, max(0, s - self.psa[0]), max(0, s - self.start), max(0, s - self.psa[0] - self.start)}, {0.0, d, max(0, d - self.da)}, (0, 1))):
            left = A
            first = min(n, left) if self.y >= 2027 else 0.0  # from 2027-28 rent, interest and dividends come after other income
            left -= first
            aS = min(aS, left); left -= aS; aD = min(aD, left); left -= aD
            if rf: aR = min(r, left); left -= aR; aN = min(n - first, left); left -= aN
            else: aN = min(n - first, left); left -= aN; aR = min(r, left); left -= aR
            aN += first
            x = min(s - aS, left); aS += x; left -= x; aD += min(d - aD, left)
            N, R, Q, D = n - aN, r - aR, s - aS, d - aD
            tot = N + R + Q + D
            if self.y >= 2027 and not scot:
                t = self.nonsav(N, scot, ext) + band([(0, self.prop[0]), (lo, self.prop[1]), (hi, self.prop[2])], N, N + R)
            else: t = self.nonsav(N + R, scot, ext)
            ns = N + R
            zero = min(Q, max(0.0, self.start - ns))
            psa = self.psa[0] if tot <= lo else self.psa[1] if tot <= hi else self.psa[2]
            nil = min(Q - zero, psa)
            sc = [(0, self.sav[0]), (lo, self.sav[1]), (hi, self.sav[2])]
            t += band(sc, ns + zero + nil, ns + Q)
            sc = [(0, self.div[0]), (lo, self.div[1]), (hi, self.div[2])]
            t += band(sc, ns + Q + min(D, self.da), ns + Q + D)
            best = min(best, t)
        return best


@pytest.mark.parametrize("year", YEARS)
def test_draw(year):
    homes = draw(year)
    ppl = [d for h in homes for un in h["units"] for d in un]
    hid = [i for i, h in enumerate(homes) for un in h["units"] for _ in un]
    v = lambda sim, n: np.asarray(sim.calculate(n, year), dtype=float)
    hh = lambda sim, n: np.asarray(sim.calculate(n, year, map_to="household"), dtype=float)
    OUT = ["household_net_income", "universal_credit", "pension_credit", "housing_benefit", "council_tax_reduction", "income_tax"]
    own = build(year, homes)
    has = "gift_aid_charge" in own.tax_benefit_system.variables
    res = {"own": [hh(own, o).round(2).tolist() for o in OUT]}
    if has:
        off = build(year, homes, True)
        res["off"] = [hh(off, o).round(2).tolist() for o in OUT]
        law = Law(own.tax_benefit_system, year)
        q = {n: v(own, n) for n in ["taxable_employment_income", "taxable_self_employment_income", "taxable_pension_income", "taxable_social_security_income", "taxable_property_income",
             "taxable_savings_interest_income", "taxable_dividend_income", "capital_gains_tax", "property_finance_cost_relief", "pension_tax_allowance", "makes_marriage_allowance_election", "pension_contributions_relief",
             "income_tax_before_winter_fuel_payment_charge", "net_income", "gift_aid_charge", "personal_allowance", "income_tax_pre_charges"]}
        t0 = {n: v(off, n) for n in ["legacy_means_test_deducted_income_tax", "council_tax_reduction_income_tax_on_other_counted_income", "uc_income_tax_on_earnings", "uc_income_tax_on_trade"]}
        n = len(ppl); charge, ras, part, trade, elect = (np.zeros(n) for _ in range(5)); cover = np.zeros(n)

        def person(i, dA, red):
            """(tax due with the contribution in income, charge) with the allowance moved by dA and a Step 6 reduction red"""
            d = ppl[i]; scot = homes[hid[i]]["region"] == "SCOTLAND"
            E, Tr, Pn, R = (max(0.0, q[k][i]) for k in ["taxable_employment_income", "taxable_self_employment_income", "taxable_pension_income", "taxable_property_income"])
            Pn += max(0.0, q["taxable_social_security_income"][i])
            Sv, Dv = max(0.0, q["taxable_savings_interest_income"][i]), max(0.0, q["taxable_dividend_income"][i])
            gg = d[G] / (1 - law.basic); c = min(d[RAS], q["pension_contributions_relief"][i])
            A = max(0.0, law.allowance(E + Tr + Pn + R + Sv + Dv, gg + c) + dA)
            s5 = law.step5(E + Tr + Pn, R, Sv, Dv, A, scot, gg + c)
            fin = (q["property_finance_cost_relief"][i] if d["property_finance_costs"] else 0.0) + q["pension_tax_allowance"][i]
            net = max(0.0, s5 - fin - red)
            need = law.basic * gg
            ch = max(0.0, need - net - max(0.0, q["capital_gains_tax"][i])) if need else 0.0
            # tax on what the allowance sheltered: wages first, then profit, then pensions
            rem = max(0.0, A - E); x = min(rem, Tr); y = min(max(0.0, rem - Tr), Pn)
            top = max(0.0, E + Tr + Pn - A)
            tax = lambda z: law.nonsav(top + z, scot, gg) - law.nonsav(top, scot, gg)
            return net, ch, min(ch, tax(y)), min(ch, tax(x)), need, net + max(0.0, q["capital_gains_tax"][i]), c

        i = 0
        for h in homes:
            for un, m in zip(h["units"], h["married"]):
                ids = list(range(i, i + len(un))); i += len(un)
                best = {j: person(j, 0, 0) for j in ids}
                if m:
                    a, b = ids[:2]; move = 1060 if year == 2015 else float(np.ceil(law.pa * .1 / 10) * 10)
                    tot = lambda r: sum(z[0] + z[1] for z in r.values())
                    for giver, taker in ((a, b), (b, a)):
                        inc = [sum(max(0.0, q[k][j]) for k in q if k.startswith("taxable_")) for j in (giver, taker)]
                        gg = [ppl[j][G] / (1 - law.basic) for j in (giver, taker)]
                        high = 31000 if h["region"] == "SCOTLAND" and year >= 2018 else law.L[0]
                        if any(I - g - law.pa > high for I, g in zip(inc, gg)): continue
                        alt = {**best0, giver: person(giver, -move, 0), taker: person(taker, 0, law.basic * move)} if (best0 := {j: person(j, 0, 0) for j in ids}) else None
                        if tot(alt) < tot(best) - .005: best = alt; e = giver
                    if tot(best) < tot(best0) - .005: elect[e] = 1
                for j, z in best.items(): charge[j], part[j], trade[j], cover[j] = z[1], z[2], z[3], z[5]; ras[j] = z[0] - law.basic * z[6]
        gb = np.array([homes[k]["region"] != "NORTHERN_IRELAND" and d["age"] >= 68 for k, d in zip(hid, ppl)])
        feed = {"gift_aid_charge": charge, "legacy_means_test_deducted_income_tax": t0["legacy_means_test_deducted_income_tax"] + part,
                "council_tax_reduction_income_tax_on_other_counted_income": t0["council_tax_reduction_income_tax_on_other_counted_income"] + part * gb,
                "uc_income_tax_on_earnings": t0["uc_income_tax_on_earnings"] + trade, "uc_income_tax_on_trade": t0["uc_income_tax_on_trade"] + trade,
                "makes_marriage_allowance_election": q["makes_marriage_allowance_election"]}
        led = build(year, homes, False, feed)
        res["law"] = [hh(led, o).round(2).tolist() for o in OUT]
        c = np.array([z[RAS] for z in ppl]) > 0
        fix = np.where(c, q["income_tax_before_winter_fuel_payment_charge"] - ras, 0.0)
        res["fix"] = np.bincount(hid, fix, len(homes)).round(2).tolist()
        res["ch"] = [charge.round(2).tolist(), q["gift_aid_charge"].round(2).tolist()]
        res["el"] = [elect.astype(int).tolist(), (q["makes_marriage_allowance_election"] > 0).astype(int).tolist()]
        res["net"] = [cover.round(2).tolist(), q["income_tax_before_winter_fuel_payment_charge"].round(2).tolist()]
    t = base64.b64encode(zlib.compress(json.dumps(res, separators=(",", ":")).encode(), 9)).decode()
    pytest.fail("\n".join(f"DRAW|{year}|{k // 3000:02d}|{t[k:k + 3000]}|" for k in range(0, len(t), 3000)), pytrace=False)
