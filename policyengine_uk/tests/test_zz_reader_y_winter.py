import datetime, itertools, zlib
import pytest
from policyengine_uk.tests.zz_common_y import OLD, Old, run
LAST = {2015:927,2016:925,2017:924,2018:923,2019:922,2020:927,2021:926,2022:925,2023:924,2024:922,2025:921,2026:927}
def last(year):
    d = datetime.date(year, 9, 21)  # third Monday is 15-21; its Sunday 21-27
    while d.weekday() != 6: d += datetime.timedelta(1)
    if year in LAST: assert (d.month*100+d.day) == LAST[year]
    return d
def num(d): return d.year*10000+d.month*100+d.day
def born(d, year):
    return {"age": year-d.year-((d.month,d.day)>(10,6)), "date_of_birth": num(d), "is_claimant_or_partner": True, "is_parent": False, "pension_credit_reported": 0, "private_pension_income": 0}
AMT = lambda year, nation: {}
def amounts(year, region, sim_p):
    p = sim_p
    return [p.lower, p.higher, p.lower_shared, p.higher_shared_with_under_80, p.higher_shared_with_80_or_over]
HAND = {"WFP":[200,300,100,200,150], 2025:[203.40,305.10,101.70,203.40,152.55], 2026:[211.15,316.70,None,None,158.35]}
@pytest.mark.parametrize("year", range(2015, 2031))
def test_winter(year):
    L = last(year); wk = datetime.date(L.year-80, L.month, L.day); one = datetime.timedelta(1)
    B = {"old": datetime.date(year-82,3,1), "eve": wk-one, "last": wk, "next": wk+one, "oct1": datetime.date(year-80,10,1), "oct7": datetime.date(year-80,10,7)}
    T = {"75": datetime.date(year-75,5,1), "80": datetime.date(year-80,5,1), "85": datetime.date(year-85,5,1), "lateoct1": datetime.date(year-80,10,1)}
    in80 = lambda d: datetime.date(d.year+80, d.month, d.day) <= L
    homes, meta = [], []
    for (a, da), (b, db) in itertools.combinations_with_replacement(B.items(), 2):
        for rep in ("both", "first", "none"):
            for third in ((), ("75",), ("80",), ("lateoct1",), ("80pc",), ("80", "85"), ("75", "80")):
                for region in ("NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"):
                    fa = {**born(da, year), "_id": "a"}; fb = {**born(db, year), "_id": "b"}
                    for x, on in ((fa, rep in ("both", "first")), (fb, rep == "both")):
                        x["pension_credit_reported"] = 500 if on else 0
                    if rep == "none":
                        fa["private_pension_income"] = fb["private_pension_income"] = 25_000
                    fams = [[fa, fb]]; res = [("a", da, rep != "none"), ("b", db, rep != "none")]
                    for k, t in enumerate(third):
                        pc = t.endswith("pc"); d = T[t.replace("pc", "")]
                        fams.append([{**born(d, year), "_id": f"t{k}", "pension_credit_reported": 500 if pc else 0, "private_pension_income": 0 if pc else 25_000}])
                        res.append((f"t{k}", d, pc))
                    homes.append((region, fams)); meta.append((a, b, rep, third, region, res))
    V = ["winter_fuel_payment", "pension_age_winter_heating_payment", "pension_credit", "household_net_income"]
    new = run(homes, year, V); old = run(homes, year, V, Old) if OLD else new
    from policyengine_uk import CountryTaxBenefitSystem
    P = CountryTaxBenefitSystem().parameters(f"{year}-04-30").gov
    wfp, paw = [amounts(year, "", x) for x in (P.dwp.winter_fuel_payment.amount, P.social_security_scotland.pawhp.amount)]
    if year <= 2026:
        assert wfp == HAND["WFP"], wfp
        if year in HAND: assert all(h is None or abs(h-x) < .001 for h, x in zip(HAND[year], paw)), paw
    bad, moves, kinds, disorder, n, pcm = [], 0, {}, 0, 0, 0
    for h, (a, b, rep, third, region, res) in enumerate(meta):
        scot = region == "SCOTLAND" and year >= 2024
        lo, hi, ls, hu, h8 = paw if scot else wfp
        d = {r[0]: r[1] for r in res}
        # hand rule: a couple on Pension Credit gets one payment, to the reporter; both: the one 80 in time, else elder.
        ent = {}
        for i, dob, pc in res:
            ent[i] = pc or year != 2024
        payee = None
        if rep == "first": payee = "a"
        if rep == "both":
            e = {i: (in80(d[i]), born(d[i], year)["age"]) for i in "ab"}
            payee = "a" if e["a"] > e["b"] else "b" if e["b"] > e["a"] else None
        for o in (0, 1):
            got = {i: new["winter_fuel_payment"][h, o, i] + new["pension_age_winter_heating_payment"][h, o, i] for i in d}
            was = {i: old["winter_fuel_payment"][h, o, i] + old["pension_age_winter_heating_payment"][h, o, i] for i in d}
            n += 1
            e2 = dict(ent)
            if rep != "none":
                paid = payee or ("a" if got["a"] else "b")
                e2["b" if paid == "a" else "a"] = False
            exp = {}
            for i, dob, pc in res:
                if not e2[i]: exp[i] = 0; continue
                if pc:
                    eighty = in80(dob) or (i in "ab" and rep != "none" and (in80(d["a"]) or in80(d["b"])))
                    exp[i] = hi if eighty else lo; continue
                oth = [j for j in e2 if j != i and e2[j]]; o80 = any(in80(d[j]) for j in oth)
                exp[i] = (h8 if o80 else hu if oth else hi) if in80(dob) else (ls if oth else lo)
            if any(abs(exp[i]-got[i]) > .02 for i in d): bad.append((a, b, rep, third, region[:2], o, got, {i: round(x, 2) for i, x in exp.items()}))
            pcm += any(abs(new["pension_credit"][h, o, i]-old["pension_credit"][h, o, i]) > .001 for i in d)
            if got != was:
                moves += 1
                other = {i: old["winter_fuel_payment"][h, 1-o, i] + old["pension_age_winter_heating_payment"][h, 1-o, i] for i in d}
                k = (a, b, rep, "=other order" if got == other else "NOT other order", round(new["household_net_income"][h,o,"a"]-old["household_net_income"][h,o,"a"], 2))
                kinds[k] = kinds.get(k, 0) + 1
        g = [{i: new["winter_fuel_payment"][h, o, i] + new["pension_age_winter_heating_payment"][h, o, i] for i in d} for o in (0, 1)]
        disorder += any(g[0][i] != g[1][i] for i in d if i[0] == "t")
    dig = zlib.crc32(repr(sorted((v, k, x) for v in V for k, x in old[v].items())).encode())
    agg = {}
    for k, c in kinds.items(): agg.setdefault(k[:4], {})[k[4]] = c
    pytest.fail(f"{year} n={n} wrong_v_hand={len(bad)} moved={moves} pc_moves={pcm} third_order_dependent={disorder} olddigest={dig:08x}\n" + "\n".join(f"{k} {v}" for k, v in agg.items())[:900] + ("\nBAD " + repr(bad[:2])[:700] if bad else ""), pytrace=False)
