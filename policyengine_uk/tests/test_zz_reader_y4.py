import warnings
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.tests.test_zz_reader_y import SMP, SPP, MA, R, OUT
from policyengine_uk.tests.test_zz_reader_y3 import frame, NEW
if NEW: from policyengine_uk.tests.test_zz_reader_y2 import fm, sim, hand, S

def pair(year, seed, n=60):
    r = np.random.default_rng(seed); res = []
    kinds = {}
    for mode in ("none", "facts", "cash"): kinds[mode] = [{}, {}, {}]
    U = lambda a: float(np.round(a, 2))
    for h in range(n):
        homes = {m: [] for m in kinds}
        for b in range(1 + (h % 3 == 0)):
            couple, kids = r.random() < .6, int(r.integers(1, 4)); fam = []
            claims = bool(r.random() < .7)
            for a in range(1 + couple):
                base = {"age": int(r.integers(20, 45)), "employment_income": U(r.choice([0, 3000, 9000, 12500, 16000, 26000, 49000, 99000])), "savings_interest_income": U(r.choice([0, 0, 800, 3000]))}
                if r.random() < .15: base["self_employment_income"] = U(r.choice([-3000, 4000]))
                pay, awe = (SPP, SMP)[a == 0], U(r.choice([-500, 0, 110, 118, 124, 127, 135, 190, 215.9, 300, 700]))
                qy = int(r.choice([0, year, year - 1])); d1, d2 = (int(r.integers(-2, 45)), int(r.integers(-3, 240))) if a == 0 else (0, int(r.integers(-2, 16)))
                full = {**base, pay + "_average_weekly_earnings": awe, pay + "_continuous_employment": bool(r.random() < .92), pay + "_qualifying_year": qy}
                if a == 0: full |= {SMP + "_earnings_related_weeks": d1 / 7, SMP + "_later_weeks": d2 / 7}
                else: full |= {SPP + "_paid_weeks": d2 / 7}
                amt = hand(year, awe, max(d1, 0), max(d2, 0), qy, cap2=231 if a == 0 else 14) if full[pay + "_continuous_employment"] and awe > 0 else 0.0
                wk = (min(max(d1, 0), 42) + min(max(d2, 0), 231 if a == 0 else 14)) / 7
                q = f"p{h}_{b}_{a}"; fam.append(q)
                for m, d in (("none", base), ("facts", full), ("cash", {**base, pay: amt, pay + "_weeks": wk if amt else -1.0})): kinds[m][0][q] = {k: {year: v} for k, v in d.items()}
            for k in range(kids):
                q, age = f"k{h}_{b}_{k}", int(r.integers(0, 12)); fam.append(q)
                for m in kinds: kinds[m][0][q] = {"age": {year: age}}
            rent = float(r.choice([0, 6000, 9600]))
            for m in kinds: kinds[m][1][f"b{h}_{b}"] = {"members": fam, "would_claim_uc": {year: claims}}; homes[m] += fam
        for m in kinds: kinds[m][2][f"h{h}"] = {"members": homes[m], "region": {year: R[h % 5]}, "rent": {year: rent}, "tenure_type": {year: "RENT_PRIVATELY"}, "council_tax": {year: 1300.0}}
    return {m: Simulation(situation=dict(people=a, benunits=b, households=c)) for m, (a, b, c) in kinds.items()}

@pytest.mark.skipif(not NEW, reason="branch only")
@pytest.mark.parametrize("part", range(4))
def test_families(part):
    L = []
    for y in range(2015, 2027):
        if y % 4 != part: continue
        s = pair(y, 9000 + y); c = lambda m, v: np.asarray(s[m].calculate(v, y), float)
        gaps = [f"{v}:{np.abs(c('facts', v) - c('cash', v)).max():.2f}" for v in OUT if np.abs(c("facts", v) - c("cash", v)).max() > .011]
        d = c("facts", "household_net_income") - c("none", "household_net_income"); i = np.argsort(d)[:2]
        w = [f"h{j} {R[j % 5]} net {d[j]:.2f} pay {np.asarray(s['facts'].calculate('employment_benefits', y, map_to='household'), float)[j]:.2f} " + ",".join(f"{v[:14]} {(np.asarray(s['facts'].calculate(v, y, map_to='household'), float) - np.asarray(s['none'].calculate(v, y, map_to='household'), float))[j]:.0f}" for v in ("universal_credit", "scottish_child_payment", "best_start_grant", "child_tax_credit", "housing_benefit", "income_tax", "national_insurance")) for j in i if d[j] < -.01]
        L.append(f"{y} gain {(d > .01).sum()} same {(abs(d) <= .01).sum()} lose {(d < -.01).sum()} gaps facts-cash {gaps} losers {w}")
    pytest.fail("\n" + "\n".join(L), pytrace=False)

def test_other():
    L = []
    one = lambda s, v, y: ",".join(f"{x:.2f}" for x in np.asarray(s.calculate(v, y), float))
    s = frame({"trading_loss": {2025: 5000.}, "employment_income": {2025: 30000.}}); V = ("trading_loss", "ni_class_4_trading_loss", "ni_class_4_losses_brought_forward", "income_tax", "household_net_income")
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always"); d = UKSingleYearDataset.from_simulation(s, 2026); t = Simulation(dataset=d)
        L.append("trading_loss25 export26: now " + " ".join(f"{v}={one(s, v, 2026)}" for v in V) + " reload " + " ".join(f"{v}={one(t, v, 2026)}" for v in V) + f" warn {[str(x.message)[:90] for x in w if 'LeftOut' in x.category.__name__]}")
    if NEW:
        c = [fm(500, {2026: 6}, {2026: 33}), {"age": 30, SMP: {2025: 5000}}]
        a = sim(c); k = a.clone(); L.append(f"omission: {one(a, S[0], 2026)} clone {one(k, S[0], 2026)} branch {one(a.get_branch('x'), S[0], 2026)} reform {one(sim(c, reform={'gov.hmrc.income_tax.allowances.personal_allowance.amount': {'2026': 9000}}), S[0], 2026)}")
        s = frame({SMP + "_average_weekly_earnings": {2025: 125.}, SMP + "_continuous_employment": {2025: True}})
        s.set_input(SMP + "_earnings_related_weeks", 2025, np.array([6.])); s.set_input(SMP + "_later_weeks", 2025, np.array([1.])); s.set_input(SMP + "_later_weeks", 2026, np.array([32.]))
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always"); t = Simulation(dataset=UKSingleYearDataset.from_simulation(s, 2026))
            L.append(f"weeks set later: now {one(s, S[0], 2026)} reload {one(t, S[0], 2026)} warn {[str(x.message)[:300] for x in w if 'LeftOut' in x.category.__name__]}")
    pytest.fail("\n" + "\n".join(L), pytrace=False)
