import importlib
import numpy as np
from policyengine_uk import Simulation

D = "council_tax_reduction_tax_deduction"
O = "council_tax_reduction_income_tax_on_other_counted_income"
T = "income_tax_before_winter_fuel_payment_charge"
C = "income_tax_charges"
A = "council_tax_reduction"


def build(claims, Y):
    """claims: list of (region, council_tax, [adult dicts], kids)"""
    S = {"people": {}, "benunits": {}, "households": {}}
    for i, (region, ct, adults, kids) in enumerate(claims):
        names = []
        for j, p in enumerate(adults):
            names.append(f"a{i}_{j}")
            S["people"][names[-1]] = {k: {Y: v} for k, v in {"age": 72, **p}.items()}
        for c in range(kids):
            names.append(f"c{i}_{c}")
            S["people"][names[-1]] = {"age": {Y: 4 + c}}
        S["benunits"][f"b{i}"] = {"members": names, "is_married": {Y: len(adults) > 1}, "would_claim_uc": {Y: False},
                                  "would_claim_pc": {Y: False}, "would_claim_child_benefit": {Y: True}}
        S["households"][f"h{i}"] = {"members": names, "region": {Y: region}, "council_tax": {Y: ct}}
    return S


def run(claims, Y, version=None, reform=None):
    sim = Simulation(situation=build(claims, Y), **({"reform": reform} if reform else {}))
    if version:
        for name, part in ((D, "ded"), (O, "oth")):
            v = sim.tax_benefit_system.variables[name]
            old = getattr(importlib.import_module(f"policyengine_uk.tests.zz_{version}_{part}"), name)
            for start in v.formulas:
                v.formulas[start] = old.formula
    return sim


def val(sim, v, Y):
    return np.asarray(sim.calculate(v, Y), float)


def bu(sim, v, Y):
    m = val(sim, "is_council_tax_reduction_applicant_or_partner", Y)
    return np.asarray(sim.map_result(val(sim, v, Y) * m, "person", "benunit", how="sum"), float)


def tax_part(sim, claims, Y):
    sc = np.array([c[0] == "SCOTLAND" for c in claims])
    n = np.where(sc, bu(sim, "council_tax_reduction_scotland_self_employment_deductions", Y), bu(sim, "pension_credit_self_employment_deductions", Y))
    return val(sim, D, Y) - n - bu(sim, "ni_class_1_employee", Y)


def draw(seed, n, entered=False):
    r = np.random.default_rng(seed)
    m = lambda hi, p: int(r.integers(1, hi)) if r.random() < p else 0
    out = []
    for i in range(n):
        big = r.random() < 0.4
        adults = []
        for j in range(int(r.integers(1, 3))):
            pen = int(r.integers(5_000, 95_000 if big else 26_000))
            share = min(m(6_000, 0.4), pen)
            interest = m(60_000 if big else 9_000, 0.4)
            other = min(m(5_000, 0.3), interest)
            prof = m(15_000, 0.35)
            p = dict(age=44 if (j and r.random() < 0.15) else 72, private_pension_income=pen, state_pension=m(12_000, 0.5),
                     part_2_capital_income=share + other, part_2_capital_income_in_private_pension=share,
                     part_2_capital_value=int(r.choice([0, 5_000, 10_000, 10_001])), employment_income=m(90_000 if big else 15_000, 0.4),
                     self_employment_income=m(25_000, 0.2) - m(6_000, 0.05), savings_interest_income=interest,
                     dividend_income=m(10_000, 0.25), miscellaneous_income=m(4_000, 0.15), property_income=prof,
                     property_finance_costs=m(15_000, 0.6) if prof else 0, gift_aid=m(3_000, 0.1))
            if entered:
                p[C] = int(r.choice([-500, 0, 0, 100, 703, 2_000]))
                p[T] = int(r.choice([0, 100, 703, 2_000, 9_000, 30_000]))
            adults.append(p)
        out.append((["SOUTH_EAST", "WALES", "SCOTLAND"][i % 3], 4_000, adults, int(r.integers(1, 3)) if r.random() < 0.5 else 0))
    return out


def report(rows):
    raise AssertionError("\nZZ " + "\nZZ ".join(str(r)[:380] for r in rows))


def test_report_households():
    rows = []
    base = dict(private_pension_income=14_070, employment_income=600)
    for region in ("SOUTH_EAST", "WALES", "SCOTLAND"):
        for Y in (2026, 2027):
            claims = [(region, 2_000, [{**base, T: t, C: c}], 0) for t, c in ((200, 100), (100, 100), (420, 0), (200, 0), (200, -100), (0, 0), (0, 100), (400, 100), (400.01, 100), (100, 200))]
            claims.append((region, 2_000, [{**base, T: 420, C: 0}, dict(age=70, private_pension_income=14_070, **{T: 300, C: 300})], 0))
            claims.append((region, 2_000, [dict(age=40, employment_income=30_000, **{T: 5_000, C: 1_000})], 1))
            for k in (None, "head", "main"):
                s = run(claims, Y, k)
                rows.append((region, Y, k or "new", "ded", val(s, D, Y).round(2).tolist(), "award", val(s, A, Y).round(2).tolist()))
    for Y, cost in ((2025, 100), (2026, 100), (2027, 1_000), (2028, 1_000)):
        p = dict(private_pension_income=15_600, part_2_capital_income=600, part_2_capital_income_in_private_pension=600, property_income=cost, property_finance_costs=cost, uses_property_allowance=False)
        claims = [(g, 2_000, [{**p, "part_2_capital_value": cap}], 0) for g in ("SCOTLAND", "SOUTH_EAST", "WALES") for cap in (10_000, 10_000.01, 0)]
        for k in (None, "head", "main"):
            s = run(claims, Y, k)
            rows.append((Y, k or "new", "P2 ded", val(s, D, Y).round(2).tolist(), "T", val(s, T, Y).round(2).tolist()))
    # HB / PC: an excluded pension share creates a transfer
    Y = 2026
    couple = [dict(state_pension=11_310, private_pension_income=2_000, part_2_capital_income=2_000, part_2_capital_income_in_private_pension=2_000, part_2_capital_value=10_000), dict(state_pension=15_570)]
    s = run([("SOUTH_EAST", 2_000, couple, 0)], Y)
    for v in (D, "housing_benefit_applicable_income", "pension_credit_income", T, "marriage_allowance", "income_tax"):
        try:
            rows.append((v, val(s, v, Y).round(2).tolist()))
        except Exception as e:
            rows.append((v, repr(e)[:200]))
    report(rows)


def test_drawn():
    rows = []
    for Y, seed in ((2024, 1), (2026, 2), (2027, 3), (2028, 4)):
        claims = draw(seed, 700)
        s = run(claims, Y)
        nowage = run([(r, ct, [{**p, "employment_income": 0} for p in a], k) for r, ct, a, k in claims], Y)
        t, c, c0 = bu(s, T, Y), bu(s, C, Y), bu(nowage, C, Y)
        x = tax_part(s, claims, Y)
        pens = val(s, "council_tax_reduction_pensioner", Y) > 0
        limit = np.maximum(0, t - np.minimum(c, c0))
        rows.append((Y, "pens", int(pens.sum()), "charged", int((c > 0).sum()), "neg", int((x[pens] < -0.06).sum()), "over", int((x > limit + 0.06)[pens].sum())))
        # supply the tax that the model itself works out
        tax = val(s, T, Y)
        sup = run(claims, Y)
        sup.set_input(T, Y, tax)
        d, d2 = val(s, D, Y), val(sup, D, Y)
        bad = np.flatnonzero((abs(d - d2) > 0.06) & pens)
        rows.append((Y, "own tax supplied differs", len(bad)))
        rows += [("  own", i, claims[i], d[i], d2[i]) for i in bad[:3]]
        for k in ("head", "main"):
            o = val(run(claims, Y, k), D, Y)
            up, dn = np.flatnonzero(d > o + 0.05), np.flatnonzero(d < o - 0.05)
            nof = [i for i in dn if not any(p["property_finance_costs"] for p in claims[i][2])]
            rows.append((Y, "vs", k, "up", len(up), "down", len(dn), "down without finance costs", len(nof), "nonpens", int(((abs(d - o) > 0.05) & ~pens).sum())))
            for i in (list(up[:2]) + list(dn[:2]) if k == "head" else nof[:3]):
                rows.append(("  ", i, claims[i][0], claims[i][3], round(o[i], 2), round(d[i], 2), [{a: b for a, b in p.items() if b} for p in claims[i][2]]))
        diff = []
        for i in range(0, 700, 20):
            one = run([claims[i]], Y)
            a = val(one, D, Y)[0]
            if abs(a - d[i]) > 0.03:
                diff.append((i, a, d[i]))
        rows.append((Y, "alone differs from batch", len(diff), diff[:3]))
    report(rows)


def test_entered_and_reforms():
    rows = []
    for Y, seed in ((2026, 12), (2027, 13)):
        claims = draw(seed, 900, entered=True)
        s = run(claims, Y)
        t, c = bu(s, T, Y), bu(s, C, Y)
        x = tax_part(s, claims, Y)
        pens = val(s, "council_tax_reduction_pensioner", Y) > 0
        limit = np.maximum(0, t - np.maximum(c, 0))
        rows.append((Y, "entered: pens", int(pens.sum()), "neg", int((x[pens] < -0.06).sum()), "over", int((x > limit + 0.06)[pens].sum())))
        d = val(s, D, Y)
        for k in ("head", "main"):
            o = val(run(claims, Y, k), D, Y)
            up, dn = np.flatnonzero(d > o + 0.05), np.flatnonzero(d < o - 0.05)
            rows.append((Y, "entered vs", k, "up", len(up), "down", len(dn), "nonpens", int(((abs(d - o) > 0.05) & ~pens).sum())))
            for i in up[:2] if k == "head" else []:
                rows.append(("  ", i, claims[i][0], claims[i][3], round(o[i], 2), round(d[i], 2), [{a: b for a, b in p.items() if b} for p in claims[i][2]]))
        diff = [(i, a, d[i]) for i in range(0, 900, 30) if abs((a := val(run([claims[i]], Y), D, Y)[0]) - d[i]) > 0.03]
        rows.append((Y, "entered: alone differs", len(diff), diff[:3]))
    Y = 2026
    claims = draw(77, 600)
    for name, reform in (
        ("basic rate 25%", {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026": 0.25}}),
        ("PA 15,000", {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2026": 15_000}}),
        ("CB charge from 30,000", {"gov.hmrc.income_tax.charges.CB_HITC.phase_out_start": {"2026": 30_000}, "gov.hmrc.income_tax.charges.CB_HITC.phase_out_end": {"2026": 40_000}}),
    ):
        try:
            s = run(claims, Y, reform=reform)
            nw = run([(r, ct, [{**p, "employment_income": 0} for p in a], k) for r, ct, a, k in claims], Y, reform=reform)
            x = tax_part(s, claims, Y)
            limit = np.maximum(0, bu(s, T, Y) - np.minimum(bu(s, C, Y), bu(nw, C, Y)))
            pens = val(s, "council_tax_reduction_pensioner", Y) > 0
            o = val(run(claims, Y, "main", reform), D, Y)
            d = val(s, D, Y)
            dn = [i for i in np.flatnonzero(d < o - 0.05) if not any(p["property_finance_costs"] for p in claims[i][2])]
            rows.append((name, "charged", int((bu(s, C, Y) > 0).sum()), "neg", int((x[pens] < -0.06).sum()), "over", int((x > limit + 0.06)[pens].sum()), "up vs main", int((d > o + 0.05).sum()), "down, no finance costs", len(dn)))
        except Exception as e:
            rows.append((name, repr(e)[:300]))
    report(rows)
