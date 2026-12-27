"""Throwaway: the payment of FA 2004 s. 193A worked out from the Acts, one person at a time."""

import numpy as np

from policyengine_uk import Simulation

PAY = "low_earners_pension_payment"
OFF = {"gov.hmrc.pensions.low_earners_pension_payment.in_effect": {"2015-01-01.2040-01-01": False}}
EPS = 0.005
REGIONS = {"E": "SOUTH_EAST", "W": "WALES", "S": "SCOTLAND", "N": "NORTHERN_IRELAND"}


def build(year, homes, entries=None, **options):
    """homes: (nation, [families]); a family is a list of people (dicts)."""
    people, benunits, households = {}, {}, {}
    i = 0
    for h, (nation, families) in enumerate(homes):
        everyone = []
        for family in families:
            names = []
            for m in family:
                extra = {k: v[i] for k, v in (entries or {}).items() if v[i] is not None}
                people[f"p{i}"] = {k: {year: x} for k, x in {"age": 45, **m, **extra}.items()}
                names.append(f"p{i}")
                i += 1
            benunits[f"b{len(benunits)}"] = {"members": names}
            everyone += names
        households[f"h{h}"] = {"members": everyone, "region": {year: REGIONS[nation]}}
    return Simulation(situation={"people": people, "benunits": benunits, "households": households}, **options)


def rules(sim, year):
    h = sim.tax_benefit_system.parameters(str(year)).gov.hmrc
    p = h.income_tax
    r = p.rates
    a = lambda v: [float(x) for x in v]
    cut = float(r.wales.uk_rate_reduction)
    uk = a(r.uk.rates)[:3]
    ch = p.charges
    t = p.reliefs.pension_tax_allowance
    nsp = 52 * float(sim.tax_benefit_system.parameters(str(year)).gov.dwp.state_pension.new_state_pension.amount)
    pa = float(p.allowances.personal_allowance.amount)
    return dict(
        lim=a(r.uk.thresholds)[1:3],
        E=uk, N=uk,
        W=[uk[k] - cut + float(getattr(r.wales, n)) for k, n in enumerate(("basic", "higher", "additional"))],
        slim=a(r.scotland.rates.thresholds)[1:], S=a(r.scotland.rates.rates),
        sav=a([r.savings.basic, r.savings.higher, r.savings.additional]), div=a(r.dividends.rates)[:3],
        prop=a([r.property.basic, r.property.higher, r.property.additional]),
        pa=pa, da=float(p.allowances.dividend_allowance), start=float(r.savings_starter_rate.allowance),
        cb=(float(ch.CB_HITC.phase_out_start), float(ch.CB_HITC.phase_out_end)),
        wfp=(bool(ch.winter_fuel_payment.in_effect), float(ch.winter_fuel_payment.income_threshold)),
        pta=(float(np.ceil(round(0.2 * max(0, nsp - pa), 6))) * bool(t.in_effect), nsp),
        mca=float(p.allowances.married_couples_allowance.deduction_rate),
    )


def bands(x, limits, rates):
    """Tax on income from 0 to x."""
    tax = rates[0] * x
    for k in range(len(limits)):
        tax = tax + (rates[k + 1] - rates[k]) * np.maximum(0, x - limits[k])
    return tax


def least(r, year, nation, E, P, S, D, A, G=0.0, R=0.0, X=0.0, M=0.0, K=0.0, more=0.0):
    """Least liability (Steps 4 to 6 and the s. 227 charge) over every way to
    set the deductions A against the components (ITA 2007 s. 25), and whether a
    least way meets the Marriage Allowance rate conditions (ss. 55B(2), 55C(1)).
    G raises every limit; R + more raise them if s. 192(4) or (4A) is met."""
    A = min(A, E + P + S + D)
    if year >= 2027:  # s. 25(3A)
        k = min(A, E)
        floor, free, A = E - k, P, A - k
    else:
        floor, free = 0.0, E + P
    T = floor + free + S + D - A
    lo, hi = floor + max(0.0, free - A), min(floor + free, T)
    scot = nation == "S"
    lims = r["lim"] + (r["slim"] if scot else [])
    edges = np.array([l + g for l in lims for g in (G, G + R + more)])
    pts = np.concatenate([edges, edges + 0.01, [T, T - D, T - r["da"], floor + free + S, r["start"], r["start"] + 500, r["start"] + 1000], edges - r["da"]])
    qs = np.concatenate([[lo, hi, 0.0, floor], np.linspace(lo, hi, 9), edges, edges + 0.01, edges - 500, edges - 1000, pts - S, pts - 500, pts - 1000])
    qs = np.unique(np.clip(qs, lo, hi))
    ws = np.concatenate([np.broadcast_to(pts, (len(qs), len(pts))), qs[:, None] + np.array([0, S, 500, 1000, S / 3])], 1)
    q = np.broadcast_to(qs[:, None], ws.shape).ravel()
    w = np.clip(ws.ravel(), np.maximum(q, T - D), np.minimum(q + S, T))
    # The rates that s. 192(4) names: not savings, dividend or (2027-28) property rates.
    named = np.full(q.shape, floor) if year >= 2027 and not scot else q
    if year >= 2027 and scot:
        named = q  # property stays at Scottish rates or is separate: see below
    top = r["slim"][1] if scot else r["lim"][0]
    ext = G + (R + more) * (named > top + G + EPS)
    U = [l + ext for l in r["lim"]]
    if scot:
        SL = [r["slim"][0]] + [l + ext for l in r["slim"][1:]]
        ns = bands(q, SL, r["S"])
        flat = [r["S"][1]] + r["S"][1:]
        aa = bands(T + X, SL, flat) - bands(T, SL, flat)
        ns_ok = q <= r["slim"][2] + ext + EPS
    else:
        own = r[nation]
        if year >= 2027:
            ns = bands(floor, U, own) + bands(q, U, r["prop"]) - bands(floor, U, r["prop"])
        else:
            ns = bands(q, U, own)
        aa = bands(T + X, U, own) - bands(T, U, own)
        ns_ok = q <= U[0] + EPS
    s, d = w - q, T - w
    psa = np.where(T > U[1] + EPS, 0, np.where(T > U[0] + EPS, 500, 1000))
    zero = np.minimum(s, np.maximum(0, r["start"] - q))
    zero = zero + np.minimum(s - zero, psa)
    sv = bands(w, U, r["sav"]) - bands(q + zero, U, r["sav"])
    dn = np.minimum(d, r["da"])
    dv = bands(T, U, r["div"]) - bands(w + dn, U, r["div"])
    ok = ns_ok & ((w <= U[0] + EPS) | (s - zero <= EPS)) & ((d <= EPS) | (T <= U[0] + EPS))
    five = ns + sv + dv
    bill = np.maximum(0, five - K - M * ok) + aa
    best = bill.min()
    return best, bool(ok[bill <= best + 1e-6].any())


def facts(sim, year, homes):
    """What the household's payment turns on, from the simulation with nothing entered."""
    v = lambda n: np.asarray(sim.calculate(n, year), dtype=float)
    f = {k: v(n) for k, n in dict(
        P="taxable_property_income", S="taxable_savings_interest_income", D="taxable_dividend_income",
        gross="net_income_before_trade_loss_relief", L="trade_loss_relief_against_general_income", G="gift_aid_grossed_up",
        X="pension_annual_allowance_chargeable_amount", blind="blind_persons_allowance", other="other_tax_credits",
        citr="community_investment_tax_relief", mca="married_couples_allowance", costs="property_finance_costs_relievable",
        given="marriage_allowance_relinquished", got="marriage_allowance_if_income_conditions_met", age="age",
        paid_in="employee_pension_contributions", personal="personal_pension_contributions", route="uses_property_allowance",
        wage="taxable_employment_income", trade="taxable_self_employment_income",
        spa="months_since_state_pension_age",
    ).items()}
    f["wfp"] = v("winter_fuel_payment") + v("pension_age_winter_heating_payment")
    bu = np.array([b for b, fam in enumerate(fam for _, fs in homes for fam in fs) for _ in fam])
    f["bu"], f["cb"] = bu, np.asarray(sim.calculate("child_benefit", year), dtype=float)[bu]
    f["pc"] = np.asarray(sim.calculate("pension_credit", year), dtype=float)[bu] + np.asarray(sim.calculate("universal_credit", year), dtype=float)[bu]
    f["adult"] = v("is_claimant_or_partner") > 0
    f["nation"] = [n for n, fs in homes for fam in fs for _ in fam]
    earned = f["wage"] + np.maximum(0, f["trade"])
    young = f["age"] < 75
    f["N"] = np.minimum(np.maximum(0, f["paid_in"]), earned) * young
    f["R"] = np.minimum(np.maximum(0, f["personal"]), np.maximum(np.maximum(3_600, earned) - f["N"], 0)) * young
    return f


def law(sim, year, homes, f=None, no_allowance=None, given=None, got=None):
    """Each person's payment, and what it is made of."""
    r = rules(sim, year)
    f = f or facts(sim, year, homes)
    n = len(f["N"])
    given = f["given"] if given is None else given
    got = f["got"] if got is None else got
    ani = f["gross"] - f["L"] - f["G"] - f["R"] - f["N"]
    out, parts = np.zeros(n), {}
    for i in np.flatnonzero(f["N"] > 0):
        nation, N = f["nation"][i], f["N"][i]
        P, S, D, L, G, R, X = (float(f[k][i]) for k in ("P", "S", "D", "L", "G", "R", "X"))
        E = f["gross"][i] - P - S - D
        M = 0.2 * got[i] * (nation != "x")

        def bill(relief, gone, assumed=0.0, more=0.0, excluded=False):
            income = f["gross"][i] - L - G - R - relief - assumed
            pa = max(0.0, np.ceil(r["pa"] - max(0.0, round(income, 2) - 100_000) / 2 - 1e-9))
            if no_allowance is not None and no_allowance[i]:
                pa = 0.0
            pa = max(0.0, pa - gone) + f["blind"][i]
            K = f["other"][i] + f["mca"][i] * r["mca"]
            if excluded:
                K = f["other"][i] - min(f["citr"][i], f["other"][i])
            if f["costs"][i] > 0 and not f["route"][i]:
                K += (r["prop"][0]) * min(f["costs"][i], P, max(0.0, E + P - relief - L - pa))
            if f["spa"][i] > -6 and r["pta"][0]:
                K += max(0.0, r["pta"][0] - max(0.0, f["gross"][i] - relief - r["pta"][1]) / 3)
            e, p2, s2, d2 = E - relief, P, S, D
            spare = max(0.0, -e)
            return least(r, year, nation, max(0.0, e), p2, s2, d2, L + pa + spare, G, R, X, M, K, more)

        gone = given[i]
        gone0 = gone if gone <= 0 or bill(0.0, gone)[1] else 0.0
        saved = max(
            bill(0.0, gone0, excluded=x)[0] - bill(N, gone, excluded=x)[0] for x in ((False, True) if f["mca"][i] + f["citr"][i] > 0 else (False,))
        )
        if f["adult"][i]:
            others = [ani[j] for j in np.flatnonzero((f["bu"] == f["bu"][i]) & f["adult"]) if j != i]

            def charge(income, total):
                c = 0.0
                if f["cb"][i] > 0 and (not others or income > max(others)):
                    share = min(100, max(0, int((income - r["cb"][0]) / ((r["cb"][1] - r["cb"][0]) / 100) + 1e-9)))
                    c += int(int(f["cb"][i] + 1e-6) * share / 100 + 1e-9)
                if r["wfp"][0] and total > r["wfp"][1] and f["pc"][i] <= 0:
                    c += f["wfp"][i]
                return c

            total = f["gross"][i]
            saved += charge(ani[i] + N, total) - charge(ani[i], total - N)
        step3 = 0.0
        if nation in "EN":
            step3 = max(0.0, bill(0.0, gone0, assumed=N)[0] - bill(0.0, gone0, assumed=N, more=N)[0])
        rate = r["S"][1] if nation == "S" else r[nation][0]
        out[i] = round(max(0.0, rate * N + step3 - max(0.0, saved)), 2)
        parts[i] = tuple(round(float(x), 2) for x in (bill(0.0, gone0)[0], bill(N, gone)[0], saved, step3, gone, gone0, M))
    return out, parts, f
