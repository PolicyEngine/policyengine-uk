import json

import numpy as np
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import *
from policyengine_uk.tests.test_best_start_foods_early_years import (
    ADULT, BABY, ON_UC, TODDLER, born, on_uc_earning, simulate,
)
from policyengine_uk.utils.dates import grid_month, yyyymmdd_to_grid_months
from policyengine_uk.variables.household.demographic.country import Country


class healthy_start_vouchers_in_income(Variable):
    entity = Person
    definition_period = YEAR
    value_type = float

    def formula(person, period, parameters):
        return person("healthy_start_vouchers", period)

    def formula_2019(person, period, parameters):
        s = person.household("country", period) == Country.SCOTLAND
        b = person.benunit.sum(person.benunit.members("best_start_foods", period))
        v = person("healthy_start_vouchers", period)
        p = parameters(period).gov.social_security_scotland.best_start_foods
        k = (yyyymmdd_to_grid_months(p.start_date) - grid_month(period.start.year, 4)) / 12
        return where(s & (b > 0), v * k, v)

    def formula_2020(person, period, parameters):
        s = person.household("country", period) == Country.SCOTLAND
        return where(s, 0, person("healthy_start_vouchers", period))


OldVoucher = healthy_start_vouchers_in_income


class OldRule(Reform):
    def apply(self):
        self.update_variable(OldVoucher)


REGIONS = ["SCOTLAND", "SCOTLAND", "SCOTLAND", "LONDON", "NORTH_EAST", "WALES", "NORTHERN_IRELAND"]


def homes(year, n, seed):
    rng = np.random.default_rng(seed)
    P, B, H, meta = {}, {}, {}, []
    pick = lambda xs: xs[int(rng.integers(len(xs)))]
    for h in range(n):
        kind = pick(["lone parent", "couple", "couple", "single", "pensioners", "grown child with a child", "two families"])
        fams = []
        def adult(lo, hi):
            a = {"age": int(rng.integers(lo, hi)), "employment_income": float(pick([0, 0, 5000, 7600, 9000, 14000, 30000, 70000])),
                 "self_employment_income": float(pick([0, 0, 0, 6000, -4000])), "savings_interest_income": float(pick([0, 0, 300]))}
            if rng.random() < 0.45: a["healthy_start_vouchers"] = float(pick([24.75, 161.2, 221, 442, 663, 1500]))
            return a
        kids = lambda lo: [{"age": int(rng.integers(0, 6)) + 0.5} for _ in range(int(rng.integers(lo, 4)))]
        if kind == "lone parent": fams = [[adult(17, 45)] + kids(1)]
        elif kind == "couple": fams = [[adult(18, 45), adult(18, 45)] + kids(0)]
        elif kind == "single": fams = [[adult(18, 64)]]
        elif kind == "pensioners": fams = [[adult(67, 88), adult(67, 88)]]
        elif kind == "grown child with a child": fams = [[adult(48, 64), adult(48, 64)], [adult(20, 28)] + kids(1)]
        else: fams = [[adult(22, 45), adult(22, 45)] + kids(1), [adult(22, 45)] + kids(1)]
        region = pick(REGIONS); names = []
        for f, ms in enumerate(fams):
            bn = []
            for i, m in enumerate(ms):
                k = f"h{h}f{f}p{i}"; P[k] = {a: {year: v} for a, v in m.items()}; bn.append(k)
            uc = bool(rng.random() < 0.8)
            B[f"h{h}f{f}"] = {"members": bn, "would_claim_uc": {year: uc}, "would_claim_housing_benefit": {year: True}}
            names += bn
            meta.append(dict(h=h, kind=kind, region=region, rep=sum(m.get("healthy_start_vouchers", 0) for m in ms)))
        ten = pick(["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"])
        H[f"h{h}"] = {"members": names, "region": {year: region}, "tenure_type": {year: ten}, "rent": {year: 0.0 if ten == "OWNED_OUTRIGHT" else 6000.0}, "savings": {year: float(pick([0, 0, 5000, 20000]))}}
    return dict(people=P, benunits=B, households=H), meta


def clean(sit):
    probe = Simulation(situation=dict(people={"a": {"age": {2022: 30}}})).tax_benefit_system.variables
    for ent in ("benunits",):
        for u in sit[ent].values():
            for k in [k for k in u if k != "members" and k not in probe]: del u[k]
    return sit


def test_compare():
    tally, fam, bad, tot, scot = {}, 0, [], 0, 0
    for year in range(2015, 2031):
        sit, meta = homes(year, 70, 1000 + year)
        sit = clean(sit); tot += 70; fam += len(meta)
        old, new = Simulation(situation=sit, reform=OldRule), Simulation(situation=sit)
        g = lambda s, v, e: np.asarray(s.calculate(v, year, map_to=e), float)
        vo, vn = g(old, "healthy_start_vouchers_in_income", "benunit"), g(new, "healthy_start_vouchers_in_income", "benunit")
        bsf = g(new, "best_start_foods", "benunit")
        no, nn = g(old, "household_net_income", "household"), g(new, "household_net_income", "household")
        dh = np.zeros(70)
        for i, m in enumerate(meta):
            d = vn[i] - vo[i]; dh[m["h"]] += d
            scot += m["region"] == "SCOTLAND" and m["rep"] > 0 and 2019 <= year <= 2023
            if abs(d) < 1e-6: continue
            if m["region"] != "SCOTLAND" or m["rep"] == 0 or not 2019 <= year <= 2023: bad.append((year, m, d))
            k = f"{year} {'up' if d > 0 else 'down'} {'with' if bsf[i] > 0 else 'without'} model BSF"
            t = tally.setdefault(k, dict(n=0, lo=1e9, hi=-1e9, kinds={}))
            t["n"] += 1; t["lo"] = round(min(t["lo"], d), 2); t["hi"] = round(max(t["hi"], d), 2); t["kinds"][m["kind"]] = t["kinds"].get(m["kind"], 0) + 1
        assert np.allclose(nn - no, dh, atol=0.05), (year, (nn - no - dh))
    print("HOMES", tot, "FAMILIES", fam, "scottish reporters 2019-23", scot, "MOVED OUTSIDE SCOPE", len(bad), bad[:3])
    for k, t in sorted(tally.items()): print(k, json.dumps(t))
    assert False, "printed above"


def test_all_results():
    out = {}
    for year in (2019, 2022, 2025):
        sit, meta = homes(year, 60, 7 + year); sit = clean(sit)
        old, new = Simulation(situation=sit, reform=OldRule), Simulation(situation=sit)
        n = err = 0
        for name, v in new.tax_benefit_system.variables.items():
            if v.definition_period != "year" or v.value_type not in (float, int, bool): continue
            try: a, b = np.asarray(old.calculate(name, year), float), np.asarray(new.calculate(name, year), float)
            except Exception: err += 1; continue
            n += 1
            if not np.allclose(a, b, atol=1e-3, rtol=1e-6, equal_nan=True): out.setdefault(name, []).append(year)
        print(year, "read", n, "errors", err)
    names = sorted(f"{k}:{v}" for k, v in out.items()); print("MOVED", len(names))
    for i in range(0, len(names), 5): print("  ", "; ".join(names[i:i+5]))
    assert False, "printed above"


def show(label, year, fams, reform=None, extra=()):
    r = []
    for rule in (OldRule, None):
        rs = tuple(x for x in (rule, reform) if x is not None)
        s = simulate(year, fams, reform=rs or None)
        r.append([round(float(np.sum(s.calculate(v, year))), 2) for v in ("best_start_foods", "healthy_start_vouchers_in_income", "household_net_income", *extra)])
    print(label, "| main", r[0], "| repair", r[1])


def test_figures():
    m = lambda x: {"age": 29, "healthy_start_vouchers": x}
    uc = {"universal_credit": 3000}
    show("issue household", 2020, [([m(153), born(20161214, 3)], uc)])
    show("born 13 Aug 2016, 55.80", 2019, [([m(55.8), born(20160813, 3)], uc)])
    show("toddler reports only HS to August", 2019, [([m(55.8), TODDLER], uc)])
    show("toddler, no report 2019", 2019, [([ADULT, TODDLER], uc)])
    show("toddler, no report 2021", 2021, [([ADULT, TODDLER], uc)])
    show("baby+toddler 625, no report 2021", 2021, [([ADULT, BABY, TODDLER], {**uc, **{"uc_earned_income_before_work_allowance": 7500}})])
    show("baby+toddler no UC reports 663", 2020, [([m(663), BABY, TODDLER], {})])
    cut = {"gov.social_security_scotland.best_start_foods.basic_rate": {"2022": 0}}
    for x in (0, 234):
        show(f"2022 toddler reports {x}", 2022, [([m(x), TODDLER], uc)])
        s = simulate(2022, [([m(x), TODDLER], uc)], reform=cut)
        print("   repair, credit abolished", [round(float(np.sum(s.calculate(v, 2022))), 2) for v in ("best_start_foods", "healthy_start_vouchers_in_income", "household_net_income")])
    g = lambda yr, x: show(f"ssmg {yr}", yr, [([{"age": 29, "ssmg_reported": x}, {"age": 0.5}], {})], extra=("ssmg", "best_start_grant"))
    g(2017, 500); g(2020, 500); g(2020, 0)
    for year, c, i, a in [(2020, [BABY, TODDLER], on_uc_earning(650), 663), (2021, [BABY, BABY, TODDLER], on_uc_earning(625), 787.5), (2019, [born(20190909, 0)], uc, 255), (2019, [TODDLER], uc, 200.3), (2020, [born(20170305, 3)] * 2, uc, 408), (2021, [BABY, TODDLER], on_uc_earning(625), 472.5), (2023, [born(20210328, 2)], on_uc_earning(750), 24.75)]:
        show(f"row {year} {a}", year, [([m(a), *c], i)])
    assert False, "printed above"
