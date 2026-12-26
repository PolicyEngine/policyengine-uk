import importlib, random
import numpy as np
import pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

F = "is_looked_after_by_local_authority"
E_ = "policyengine_uk.variables.gov.dwp.universal_credit.childcare_element.uc_childcare_element"
D_ = "policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age.council_tax_reduction_working_age_childcare_deduction"
REG = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"]
OUT = ["uc_childcare_element", "universal_credit", "scottish_child_payment", "tax_free_childcare",
       "council_tax_reduction_working_age_childcare_deduction", "council_tax_reduction", "housing_benefit",
       "pension_credit", "benefit_cap_reduction", "household_net_income"]


def build(year, n, seed):
    r = random.Random(seed * 10000 + year)
    P, B, HH, meta = {}, {}, {}, []
    for h in range(n):
        reg = REG[h % 5]
        mem = []
        for b in range(2):
            names, facts = [], []
            a1 = r.choice([17, 19, 22, 30, 35, 41, 55, 67])
            ad = [a1] + ([max(18, a1 + r.choice([-3, 0, 5, -18, -26]))] if r.random() < 0.5 else [])
            for a in ad:
                f = {"age": a, "employment_income": r.choice([0, 6000, 12000, 25000, 43000]), "weekly_hours": r.choice([0, 16, 35])}
                if r.random() < 0.15:
                    f["childcare_expenses"] = r.choice([-300, 0, 500, 6000])
                if r.random() < 0.1:
                    f["self_employment_income"] = r.choice([-2000, 3000])
                facts.append(f)
            for _ in range(r.choice([0, 1, 1, 2, 2, 3])):
                a = r.choice([0, 2, 5, 9, 13, 15, 16, 16, 17, 17, 18, 19])
                f = {"age": a, "childcare_expenses": r.choice([0, 0, -50, 100, 3000, 9999.99, 14567.72, 30000])}
                if r.random() < 0.2:
                    f[F] = True
                if a in (16, 17) and r.random() < 0.6:
                    md = r.choice([1007, 401, 406, 831, 901, 1006])
                    yy = year - a - (1 if md > 1006 else 0)
                    f["date_of_birth"] = yy * 10000 + md
                    f["age"] = a
                facts.append(f)
            for j, f in enumerate(facts):
                nm = f"p{h}_{b}_{j}"
                P[nm] = {k: {year: v} for k, v in f.items()}
                names.append(nm)
            B[f"b{h}_{b}"] = {"members": names, "would_claim_uc": {year: r.random() < 0.9}}
            meta.append((year, reg, facts))
            mem += names
        HH[f"h{h}"] = {"members": mem, "region": {year: reg}, "council_tax": {year: 1500}, "rent": {year: r.choice([0, 6000, 15000])}, "tenure_type": {year: "RENT_PRIVATELY"}}
    return {"people": P, "benunits": B, "households": HH}, meta


class cov(Reform):
    def apply(self):
        p = self.parameters.gov.dwp.universal_credit.elements.childcare
        p.coverage_rate.update(period="year:2010:30", value=0.7)


def calc(sit, year, reform):
    s = Simulation(situation=sit, reform=reform) if reform else Simulation(situation=sit)
    res = {}
    for v in OUT:
        x = np.asarray(s.calculate(v, year), dtype=float)
        ent = s.tax_benefit_system.get_variable(v).entity.key
        if ent == "person":
            x = s.populations["benunit"].sum(x)
        elif ent == "household":
            x = np.repeat(x, 2)
        res[v] = x
    return res, s


def mainsum(benunit, period, reconstruct_pennies=False):
    from policyengine_uk.utils.capital_valuation import exact_amount
    e = benunit.members("childcare_expenses", period)
    if reconstruct_pennies:
        e = exact_amount(e)
    return benunit.sum(np.maximum(e, 0))


def sweep(gl):
    out, earns = [], list(range(16000, 64001, 1500))
    for reg in ("SCOTLAND", "WALES"):
        for lab, ex in (("17yo", {"age": 17}), ("foster3", {"age": 3, F: True}), ("16yo dob0930", {"age": 16})):
            for cost in (1000, 3000, 6000, 15000):
                vals = []
                for mode in ("branch", "main", "control"):
                    P, B, HH = {}, {}, {}
                    for i, e in enumerate(earns):
                        P[f"a{i}"] = {"age": {2025: 35}, "employment_income": {2025: e}, "weekly_hours": {2025: 35}}
                        P[f"k{i}"] = {"age": {2025: 6}, "childcare_expenses": {2025: 2000}}
                        P[f"x{i}"] = {**{k: {2025: v} for k, v in ex.items()}, "childcare_expenses": {2025: 0 if mode == "control" else cost}}
                        m = [f"a{i}", f"k{i}", f"x{i}"]
                        B[f"b{i}"] = {"members": m, "would_claim_uc": {2025: True}}
                        HH[f"h{i}"] = {"members": m, "region": {2025: reg}, "council_tax": {2025: 2000}}
                    keep = [q["uc_childcare_charges"] for q in gl]
                    if mode == "main":
                        for q in gl:
                            q["uc_childcare_charges"] = mainsum
                    try:
                        s = Simulation(situation={"people": P, "benunits": B, "households": HH})
                        vals.append((np.asarray(s.calculate("council_tax_reduction", 2025), float), np.asarray(s.calculate("universal_credit", 2025), float)))
                    finally:
                        for q, w in zip(gl, keep):
                            q["uc_childcare_charges"] = w
                (b, bu), (m, mu), (c, cu) = vals
                worse = (abs(b - c) > abs(m - c) + 0.01)
                i = int(np.argmax(abs(b - c) - abs(m - c)))
                out.append(f"SWEEP {reg} {lab} {cost}: ctr further from control than main {int(worse.sum())}/{len(earns)}; worst earn {earns[i]} main {m[i]:.2f} branch {b[i]:.2f} control {c[i]:.2f} uc {mu[i]:.0f}->{bu[i]:.0f} ctl {cu[i]:.0f}; uc diff to control {abs(bu - cu).max():.2f}")
    return out


def test_drawn():
    t, wrong, moves, ex = [], [], {v: [0, 0, 0.0, 0.0] for v in OUT}, []
    s0 = Simulation(situation={"people": {"a": {"age": {2025: 30}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}})
    gl = []
    for v in ("uc_childcare_element", "council_tax_reduction_working_age_childcare_deduction"):
        for f in s0.tax_benefit_system.get_variable(v).formulas.values():
            gl.append(getattr(f, "__func__", f).__globals__)
    branch = "uc_childcare_charges" in gl[0]
    unexplained = []
    bad = tot = badmain = 0
    for reform, years, n in ((None, range(2015, 2031), 60), (cov, [2019, 2025], 60)):
        for y in years:
            sit, meta = build(y, n, 7)
            new, s = calc(sit, y, reform)
            sums = "|".join(f"{new[v].sum():.2f}" for v in OUT)
            # own rule
            age = np.asarray(s.calculate("age", y)); cl = np.asarray(s.calculate("is_uc_claimant", y))
            ch = np.asarray(s.calculate("is_child_for_universal_credit", y)) | np.asarray(s.calculate("is_qualifying_young_person_for_universal_credit", y))
            claimed = np.asarray(s.calculate("uc_childcare_element_claimed", y)); cap = np.asarray(s.calculate("uc_maximum_childcare_element_amount", y), dtype=float)
            rate = 0.7 if reform else (0.85 if y >= 2016 else 0.7)
            k = 0; exp = []; allm = []
            for bi, (yy, reg, facts) in enumerate(meta):
                el = pc = al = 0.0; has = False
                for f in facts:
                    c = max(f.get("childcare_expenses", 0), 0); al += c
                    a = f["age"]
                    if "date_of_birth" in f:
                        d = f["date_of_birth"]; sept = d // 10000 + 16 + (d % 10000 >= 901); before = sept >= y
                    else:
                        before = a <= 16
                    lac = bool(f.get(F)) and a < 18
                    if cl[k]:
                        pc += c
                    elif ch[k] and before and not lac:
                        el += c; has = True
                    k += 1
                exp.append(min(rate * (el + (pc if has else 0)), cap[bi]) if claimed[bi] else 0)
                allm.append(min(rate * al, cap[bi]) if claimed[bi] else 0)
            exp = np.array(exp); got = new["uc_childcare_element"]
            if y == 2023:
                wr = np.zeros(len(exp), bool)  # two caps in the year: skipped by the own rule
            else:
                wr = abs(exp - got) > 0.02
            tot += int(claimed.sum()); bad += int(wr.sum())
            for i in np.where(wr)[0][:2]:
                wrong.append(f"{y} {meta[i][1]} exp {exp[i]:.2f} got {got[i]:.2f} {meta[i][2]}"[:380])
            t.append(f"{'R' if reform else ' '}{y} claimed {int(claimed.sum())} wrong {int(wr.sum())} {sums if y in (2015, 2016, 2020, 2023, 2025, 2030) else ""}")
            if branch:
                keep = [q["uc_childcare_charges"] for q in gl]
                for q in gl:
                    q["uc_childcare_charges"] = mainsum
                try:
                    old, _ = calc(sit, y, reform)
                finally:
                    for q, w in zip(gl, keep):
                        q["uc_childcare_charges"] = w
                if y in (2015, 2016, 2020, 2023, 2025, 2030):
                    t.append("   as main " + "|".join(f"{old[v].sum():.2f}" for v in OUT))
                for v in OUT:
                    d = new[v] - old[v]
                    if v == "household_net_income":
                        d = d[::2]
                    m = moves[v]; m[0] += int((d < -0.01).sum()); m[1] += int((d > 0.01).sum()); m[2] = min(m[2], d.min()); m[3] = max(m[3], d.max())
                de = new["uc_childcare_element"] - old["uc_childcare_element"]
                for v in OUT[1:-1]:
                    d = new[v] - old[v]
                    other = (abs(d) > 0.01) & (abs(de) < 0.01)
                    if other.any():
                        i = int(np.where(other)[0][0])
                        unexplained.append(f"{y} {v} {meta[i][1]} {d[i]:.2f} partner-unit elem {de[i ^ 1]:.2f}"[:200])
                d = new["council_tax_reduction"] - old["council_tax_reduction"]
                for i in np.where(d > 50)[0][:1]:
                    ex.append(f"CTR+ {y} {meta[i][1]} ctr {old['council_tax_reduction'][i]:.0f}->{new['council_tax_reduction'][i]:.0f} uc {old['universal_credit'][i]:.0f}->{new['universal_credit'][i]:.0f} {meta[i][2]}"[:380])
    t.append(f"claimed {tot} wrong {bad}")
    if branch:
        t += sweep(gl)
    if branch:
        t += [f"MOVE {v} down {m[0]} up {m[1]} min {m[2]:.2f} max {m[3]:.2f}" for v, m in moves.items()]
        t += unexplained[:8] + ex[:9]
    pytest.fail("\n".join(["TABLE"] + t + ["W " + w for w in wrong[:10]]))
