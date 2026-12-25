import numpy as np, pytest
from policyengine_uk.tests.crj.test_crj_probe import *
del test_main
from policyengine_uk.utils.employee_ni import employee_additional_rate
from policyengine_core.periods import period as per

@pytest.mark.parametrize("year", YEARS)
def test_basic_rate(year, record_property):
    f = run(year, {BR: 1}, TAX + ["gift_aid", "pays_scottish_income_tax", "household_net_income"])
    z = run(year, {BR: 1}, TAX, gifts=False)
    for v in TAX:
        if not np.array_equal(f[v], z[v]):
            i = np.flatnonzero(f[v] != z[v])
            note(record_property, f"X {v} {year} {len(i)} differ {f[v][i][:4]} {z[v][i][:4]} gifts {f['gift_aid'][i][:4]} sc {f['pays_scottish_income_tax'][i][:4]}")
    near = run(year, {BR: 1 - 1e-6}, ["income_tax"], main=True, gifts=False)["income_tax"]
    gap = np.abs(f["income_tax"] - near)
    m = run(year, {BR: 1}, ["income_tax", "adjusted_net_income"], main=True)
    g = f["gift_aid"] > 0; ok = np.isfinite(m["income_tax"]); sc = f["pays_scottish_income_tax"].astype(bool)
    d = np.where(ok, f["income_tax"] - np.where(ok, m["income_tax"], 0), 0)
    note(record_property, f"O br1 {year} gap to rate .999999 max {gap.max():.2f}; donors {g.sum()} finite on main {(ok & g).sum()} nondonors finite {(ok & ~g).sum()}; donors up {(d[g] > .005).sum()} (scots {(d[g & sc] > .005).sum()}) down {(d[g] < -.005).sum()}")
    assert gap.max() < 1

@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("case", ["uel0", "cross", "crossadd", "pt10m", "equal", "ni_open", "none"])
def test_ni(case, year, record_property):
    ref = CASES.get(case, {PT: 500, UEL: 500, LPL: 20_000, UPL: 20_000})
    ms = [(v, m) for v in ("ni_class_1_income", "ni_class_1_employee_primary", "ni_class_1_employee_additional", "ni_class_1_primary_liable", "ni_class_1_employee") for m in range(1, 13)]
    f = run(year, ref, ["ni_class_4_profits", "ni_class_4_main", "ni_class_4", "ni_class_1_employee", "ni_class_2", "ni_class_4_liable", "is_full_year_category_a_director"], months=ms)
    s = f["_"]; q = s.tax_benefit_system.parameters
    drct = f["is_full_year_category_a_director"].astype(bool) & (year == 2022)
    worst = 0
    for m in range(1, 13):
        p = per(f"{year}-{m:02d}"); c = q(p).gov.hmrc.national_insurance.class_1.employee_scale.components
        pay = f["ni_class_1_income", m].astype(float); lo, hi = c[1].threshold * 52 / 12, c[2].threshold * 52 / 12
        main = np.maximum(0, np.minimum(pay, hi) - lo) * c[1].rate
        add = np.where(pay > lo + .001, np.maximum(0, pay - hi), 0) * employee_additional_rate(q, p)
        due = (main + add) * f["ni_class_1_primary_liable", m]
        for a, b in ((f["ni_class_1_employee_primary", m], main), (f["ni_class_1_employee_additional", m], add), (f["ni_class_1_employee", m], due)):
            assert (a >= 0).all()
            worst = max(worst, np.abs(a - b)[~drct].max())
    c = q(per(str(year))).gov.hmrc.national_insurance.class_4.contribution_scale.components
    pr = f["ni_class_4_profits"].astype(float)
    main = np.maximum(0, np.minimum(pr, c[2].threshold) - c[1].threshold) * c[1].rate
    tot = main + np.maximum(0, pr - c[2].threshold) * c[2].rate
    w4 = np.abs(f["ni_class_4_main"] - main)[f["ni_class_4_liable"].astype(bool)].max() if "ni_class_4_main" in f else 0
    free = (f["ni_class_1_employee"] == 0) & (f["ni_class_2"] == 0) & f["ni_class_4_liable"].astype(bool)
    wt = np.abs(f["ni_class_4"] - tot)[free].max()
    over = (f["ni_class_4"] - tot).max()
    note(record_property, f"O ni {case} {year} class1 {worst:.3f} class4 main {w4:.3f} total {wt:.3f} (n{free.sum()}) over {over:.3f} capped {((tot - f['ni_class_4'] > .01) & f['ni_class_4_liable'].astype(bool)).sum()}")
    assert max(worst, w4, wt, over) < .05 and (f["ni_class_4"] >= 0).all()

@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("step", [0, -250])
def test_steps(step, year, record_property):
    names = AWARDS + TARIFFS
    base = run(year, {}, names); f = run(year, dict.fromkeys(STEPS, step), names); out = []
    for t in TARIFFS:
        k = (base[t] == 0) != (f[t] == 0)
        if k.any() or (f[t] < base[t]).any(): note(record_property, f"X {t} step{step} {year} {k.sum()} differ, base {base[t][k][:5]} fix {f[t][k][:5]} pc base {base['pension_credit'][k][:5]} fix {f['pension_credit'][k][:5]}, lower {(f[t] < base[t]).sum()}")
    s = base["_"]; none = np.zeros(len(base["universal_credit"]), bool)
    for t in TARIFFS: none |= base[t] > 0
    for a in AWARDS:
        x, y = base[a], f[a]
        if len(x) == len(none):
            q = ~none & (x != y)
            if q.any(): note(record_property, f"X {a} step{step} {year} no tariff but moved {q.sum()} {x[q][:4]} {y[q][:4]} pc {base['pension_credit'][q][:4]}")
            left = none & (y > 0)
        else:
            left = np.zeros(1)
        own = [t for t in TARIFFS if t.split("_tariff")[0].split("_deemed")[0].replace("uc", "universal_credit") == a]
        if len(x) == len(none):
            k = (f[own[0]] > 0) & (y > 0)
            if k.any(): note(record_property, f"X {a} step{step} {year} own tariff but award {k.sum()} {f[own[0]][k][:4]} {y[k][:4]}")
        out.append(f"{a} base{(x > 0).sum()} now{(y > 0).sum()} up{(y > x + .005).sum()} left{int(left.sum())}")
    note(record_property, f"O step{step} {year} n{len(none)} tariff{none.sum()} " + "; ".join(out))

@pytest.mark.parametrize("year", YEARS)
def test_rounding(year, record_property):
    v = ["marriage_allowance_transferable_amount", "marriage_allowance", "income_tax"]
    f = run(year, {INC: 0}, v); ten = run(year, {}, v, main=True); pen = run(year, {INC: .01}, v, main=True)
    a = np.abs(f["income_tax"] - pen["income_tax"]).max(); d = f["income_tax"] - ten["income_tax"]
    cf = run(year, {INC: 0, CPS: .25}, v); cp = run(year, {INC: .01, CPS: .25}, v, main=True)
    b = np.abs(cf["income_tax"] - cp["income_tax"]).max()
    q = f["_"].tax_benefit_system.parameters(per(str(year))).gov.hmrc.income_tax.allowances
    note(record_property, f"O inc {year} amount {f[v[0]][0]:.2f} pa {q.personal_allowance.amount} vs penny {a:.3f} cps {b:.3f}; vs 10: up{(d > .005).sum()} max {d.max():.2f} down{(d < -.005).sum()} min {d.min():.2f}")
    assert max(a, b) < .02

@pytest.mark.parametrize("year", [2025, 2026, 2029])
def test_household_charge(year, record_property):
    v = ["CB_HITC", "adjusted_net_income", "child_benefit"]
    f = run(year, {"gov.contrib.conservatives.cb_hitc_household": True}, v)
    pop = f["_"].populations; bid = np.asarray(pop["benunit"].members_entity_id)
    tot = np.bincount(bid, f["adjusted_net_income"].astype(float)); got = np.bincount(bid, f["CB_HITC"].astype(float))
    want = np.floor(np.clip(np.floor((tot - 60_000) / 200 + 1e-9), 0, 100) / 100 * np.floor(f["child_benefit"]) + 1e-6)
    note(record_property, f"O hitc {year} charged {(got > 0).sum()} worst {np.abs(got - want).max():.2f}")
