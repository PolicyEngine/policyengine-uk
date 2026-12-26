"""Throwaway check; not for the pull request."""
import json, runpy, time
from pathlib import Path
import numpy as np, pytest
from policyengine_uk import Simulation
W = runpy.run_path(str(Path(__file__).parent / "zz_worker.txt")); sit, V, CH = W["situation"], W["V"], W["CH"]
NET, T, U, G = "household_net_income", "tax_free_childcare", "universal_credit", "childcare_grant"
YR = [2022]
def par(pay, age=39, **k): return dict(age=age, employment_income=pay, hours_worked=1_900, is_parent=True, is_claimant_or_partner=True, **k)
def kid(age, born, cost, **k): return dict(age=(YR[0] * 10000 + 1006 - born) // 10000, date_of_birth=born, childcare_expenses=cost, is_parent=False, is_claimant_or_partner=False, **k)
STU = dict(childcare_grant_full_time_student=True, childcare_grant_student_finance_eligible=True); MID = dict(dla_sc_category="MIDDLE"); Q = "tax_free_childcare_eligible_declaration_periods"
def H(reg, *fams, **k): return dict(home=dict(region=reg, **k), families=[f if isinstance(f, list) and isinstance(f[0], list) else [f, {}] for f in fams])
def scot(y): return [par(60_000), kid(11, (y - 11) * 10000 + 505, 20_000, **MID), kid(6, (y - 6) * 10000 + 901, 20_000)]
def lon(p, y, **k): return [par(p, **k), kid(13, (y - 13) * 10000 + 505, 10_000, **MID)]
def homes(y, q=False):
    YR[0] = y; SCOT = scot(y); two = H("SCOTLAND", SCOT, lon(42_000, y))
    return [H("SCOTLAND", SCOT), H("LONDON", lon(41_000, y), rent=14_000.0, tenure_type="RENT_PRIVATELY", council_tax=1_800.0), H("LONDON", lon(47_000, y)), H("LONDON", lon(50_000, y)),
            H("LONDON", [[par(16_500, **STU), kid(13, (y - 13) * 10000 + 505, 20_000, **MID)], dict(would_claim_uc_childcare=False)]), two, H("SCOTLAND", lon(42_000, y), SCOT),
            H("LONDON", [lon(47_000, y), {Q: 2} if q else {}]), H("WALES", [par(45_000), par(9_500, age=68), kid(3, (y - 3) * 10000 + 505, 12_000)], council_tax=1_500.0)]
EX = ["marginal_tax_rate", "household_tax", "household_benefits", "hbai_benefits", "is_uc_entitled", "uc_award_carries_deductions", "childcare_grant_eligible", "tax_free_childcare_eligible", "winter_fuel_payment_charge", "gov_spending", "child_benefit_HITC", "poverty_gap_bhc", "in_poverty_ahc", "real_household_net_income", "hbai_household_net_income_ahc", "universal_credit_pre_benefit_cap", "council_tax_benefit"]
def val(s, v, y): return np.asarray(s.calculate(v, y, map_to="household"), dtype=float)
@pytest.mark.parametrize("y", [2022, 2026])
@pytest.mark.parametrize("part", range(4))
def test_order(y, part):
    hs = homes(y); s = Simulation(situation=sit(hs, y)); known = s.tax_benefit_system.variables; vs = [v for v in V + EX if v in known and (v in EX or any(k in v for k in ("credit", "childcare", "scottish", "heat", "warm", "cost_of_living", "best_start", "winter", "council_tax", "income_tax", "cap", "pawhp", "energy", "forgoes")))]
    ref = {NET: val(s, NET, y)}; ref.update({v: val(s, v, y) for v in vs}); out = []
    for v in vs[part::4]:
        s = Simulation(situation=sit(hs, y))
        try:
            a, n = val(s, v, y), val(s, NET, y)
            if abs(a - ref[v]).max() > .02 or abs(n - ref[NET]).max() > .02: out.append((v, a.round(2).tolist(), ref[v].round(2).tolist()))
        except Exception as e: out.append((v, repr(e)[-200:]))
    if part == 0:
        c = {v: W["evaluate"](hs, y, False)[v] for v in (NET, "warm_home_discount")}; f = W["evaluate"](hs, y, True)
        out.append(("NET", ref[NET].round(2).tolist(), "claims", c[NET].round(2).tolist(), "forgoes", f[NET].round(2).tolist(), "uc", ref[U].round(2).tolist(), "tfc", ref[T].round(2).tolist(), "whd", ref["warm_home_discount"].tolist(), c["warm_home_discount"].tolist()))
        alone = [float(W["evaluate"]([h], y)[NET][0]) for h in hs]; out.append(("alone differs", float(abs(np.array(alone) - ref[NET]).max())))
        z = homes(y, True); k = W["evaluate"](z, y); out.append(("one family enters 2 quarters, the others none: top-ups", ref[T].round(0).tolist(), k[T].round(0).tolist(), "last alone", float(W["evaluate"]([z[7]], y)[T][0])))
    pytest.fail(f"ORDER {y} part {part} of {len(vs)}: " + "\n".join(str(x)[:900] for x in out), pytrace=False)
@pytest.mark.parametrize("y,i", [(2022, 0), (2022, 1), (2023, 4), (2026, 2), (2026, 5)])
def test_axes(y, i):
    h = homes(y)[i]; n = 121; pays = np.linspace(0, 100_000, n); d = sit([h], y)
    d["axes"] = [[dict(name="employment_income", count=n, min=0, max=100_000, period=str(y))]]
    t = time.time(); s = Simulation(situation=d); a = np.asarray(s.calculate(NET, y), dtype=float); t = time.time() - t
    many = []
    for p in pays:
        q = json.loads(json.dumps(h)); q["families"][0][0][0]["employment_income"] = float(p); many.append(q)
    b = W["evaluate"](many, y)[NET]; c = W["evaluate"](many, y, False)[NET]; z = abs(a - b)
    pytest.fail(f"AXES {y} home {i}: {len(a)} points in {t:.1f} s; differ {(z > .05).sum()} worst {z.max():.2f} at {pays[z.argmax()]:.0f}; below claim {(b < c - .02).sum()}", pytrace=False)
def test_years_and_reforms():
    out = []; y = 2022; hs = homes(2022)
    d = sit(hs, 2022)
    for yy in (2023,):
        nx = json.loads(json.dumps(hs))
        for h in nx:
            for people, _ in h['families']:
                for x in people: x['age'] += 'date_of_birth' in x
        e = sit(nx, yy)
        for part in d:
            for k, x in d[part].items():
                for a, b in x.items():
                    if isinstance(b, dict): b.update(e[part][k][a])
    s1, s2 = Simulation(situation=d), Simulation(situation=d); a = [val(s1, NET, 2022), val(s1, NET, 2023)]; b = [val(s2, NET, 2023), val(s2, NET, 2022)][::-1]
    alone = [val(Simulation(situation=sit(g_, k)), NET, k) for g_, k in ((hs, 2022), (nx, 2023))]
    out.append(("years", [float(abs(p - q).max()) for p, q in zip(a, b)], [float(abs(p - q).max()) for p, q in zip(a, alone)]))
    for ref in ({"gov.hmrc.tax_free_childcare.contribution.rate": {"2020-01-01.2030-12-31": .3}}, {"gov.dwp.universal_credit.means_test.reduction_rate": {"2020-01-01.2030-12-31": .4}}, {"gov.dwp.cost_of_living_support_payment.means_tested.amount": {"2020-01-01.2030-12-31": 0}}):
        try:
            s = Simulation(situation=sit(hs, y), reform=ref); n = val(s, NET, y); base = val(s.baseline, NET, y) if getattr(s, "baseline", None) is not None else None
            cc = [val(Simulation(situation=sit(hs, y, k), reform=ref), NET, y) for k in (False, True)]
            out.append((list(ref)[0], "below claim", int((n < cc[0] - .02).sum()), "net", n.round(0).tolist(), "best", np.maximum(*cc).round(0).tolist(), "baseline as alone", None if base is None else float(abs(base - alone[0]).max())))
        except Exception as e: out.append((list(ref)[0], repr(e)[-300:]))
    pytest.fail("YEARS+REFORMS " + "\n".join(map(str, out)), pytrace=False)
