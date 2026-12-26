"""Throwaway, not for merging: made-up homes, period by period from the rules, beside the model."""
import hashlib
import numpy as np
import pytest
from policyengine_uk import Simulation

L, G, N = "student_loan_counted_for_benefits", "student_grant_counted_for_benefits", "uc_student_income_assessment_periods"
CTR = "simulated_council_tax_reduction_benunit"
PL = [("SCOTLAND", None), ("WALES", None), ("ENGLAND", "MERTON"), ("ENGLAND", "NEWHAM"), ("ENGLAND", "KINGSTON_UPON_THAMES"), ("ENGLAND", "WESTMINSTER"), ("SCOTLAND", None), ("WALES", None),
      ("ENGLAND", "OXFORD"), ("ENGLAND", None), ("NORTHERN_IRELAND", None)]
MW = 52 / 12
WK, OG, KD, FP = "council_tax_reduction_student_income_weeks", "council_tax_reduction_student_grant", "student_loan_counted_for_benefits_type", "uc_student_income_first_assessment_period"
# What a home can be: weeks, part of the grant the scheme counts, kind of loan
TRUTH = [(39, 1, "MAINTENANCE"), (43, 1, "MAINTENANCE"), (43, .5, "MAINTENANCE"), (43, 0, "MAINTENANCE"), (34, 1, "MAINTENANCE"), (52, 1, "MAINTENANCE"), (43, .4, "DOCTORAL"), (8, 1, "MAINTENANCE")]
WHY = []


def draw(year, count, seed=0, places=PL):
    r = np.random.default_rng(777 + year * 13 + seed)
    p = lambda x: r.random() < x
    homes = []
    for h in range(count):
        units = []
        for u in range(1 + p(.3)):
            top = int(r.choice([r.integers(20, 60), r.integers(55, 80)], p=[.8, .2]))
            grown = []
            for i in range(1 + p(.45)):
                a = {"age": max(18, top - int(r.integers(0, 14)) * (i > 0)), "employment_income": round(float(p(.55) * r.gamma(2, 6_500)), 2), "weekly_hours": float(r.integers(0, 41)),
                     "self_employment_income": round(float(p(.12) * r.gamma(2, 4_000)), 2), "spousal_maintenance_income": round(float(p(.1) * r.gamma(2, 900)), 2),
                     "private_pension_income": round(float(p(.1) * r.gamma(2, 1_500)), 2), "widowed_parents_allowance": round(float(p(.06) * r.uniform(300, 6_000)), 2),
                     "is_disabled_for_benefits": bool(p(.1))}
                if a["age"] > 66:
                    a["state_pension"] = round(float(r.uniform(3_000, 11_500)), 2)
                if p(.6):
                    s = {N: int(r.choice([9, 9, 9, 10, 12, int(r.integers(0, 13))]))}
                    if p(.65):
                        s[L] = round(float(r.choice([r.uniform(500, 16_000), 693 + 520 * s[N] / 12, 110 * s[N], 9_090])), 2)
                    if L not in s or p(.25):
                        s[G] = round(float(r.choice([r.gamma(2, 2_500), 693, 110 * s[N], 1_320])), 2)
                    if p(.5):
                        s["student_loans"] = round(s.get(L, 0.0) * float(r.choice([1, .5, 1.5])), 2)
                    if i and p(.3):
                        s[FP] = int(r.integers(1, 13))
                    a["S"] = s
                grown.append(a)
            kids = [{"age": int(r.integers(0, 17)), "childcare_expenses": round(float(p(.12) * r.gamma(2, 1_800)), 2)} for _ in range(int(r.choice([0, 0, 1, 1, 2, 3, 4])))]
            units.append((grown, kids, {"would_claim_uc": bool(p(.88)), "is_married": len(grown) == 2, "would_claim_council_tax_reduction": True, "would_claim_child_benefit": True,
                                        "uc_housing_costs_element": round(float(p(.6) * r.uniform(2_500, 22_000)), 2), "uc_deduction_rate": float(r.choice([0, 0, .05, .2]))}))
        homes.append((units, places[h % len(places)], float(r.choice([0, 0, 0, 0, 3_000, 7_300])), round(float(r.uniform(900, 3_200)), 2)))
    return homes


def build(homes, year, student="all", claim=True, truth=None, **kw):
    P, B, H = {}, {}, {}
    y = lambda d: {k: {year: v} for k, v in d.items() if k != "S"}
    for h, (units, (c, la), sav, ct) in enumerate(homes):
        everyone = []
        for u, (grown, kids, bu) in enumerate(units):
            mem = []
            for i, a in enumerate(grown + kids):
                k = f"p{h}_{u}_{i}"
                s = a.get("S", {})
                keep = student == "all" or (student == "others" and u > 0)
                P[k] = {**y(a), **y(s if keep else {k: v for k, v in s.items() if k == "student_loans"})}
                if keep and s and truth:
                    P[k] |= y({WK: truth[0], OG: round(truth[1] * s.get(G, 0), 2), KD: truth[2]})
                mem.append(k)
            B[f"b{h}_{u}"] = {"members": mem, **y(bu if claim or u else {**bu, "would_claim_uc": False})}
            everyone += mem
        reg = "LONDON" if la and la != "OXFORD" else "SOUTH_EAST" if c == "ENGLAND" else c
        H[f"h{h}"] = {"members": everyone, **y({"country": c, "region": reg, "savings": sav, "council_tax": ct}), **(y({"local_authority": la}) if la else {})}
    return Simulation(situation={"people": P, "benunits": B, "households": H}, **kw)


def p2(x):
    return np.floor(np.round(np.asarray(x, float) * 100, 3) + .5) / 100


def heads(homes):
    out, u = [], 0
    for units, *_ in homes:
        out.append(u)
        u += len(units)
    return np.array(out)


def oracle(homes, year, s0, sN, truth):
    """The first family's payment and reduction for the year, and whether this sum gives the model's own figures with no student income."""
    b = heads(homes)
    g = lambda s, v: np.array(s.calculate(v, year, map_to="benunit"), float)[b]
    par = s0.tax_benefit_system.parameters(f"{year}-04-30").gov
    taper = float(par.dwp.universal_credit.means_test.reduction_rate)
    la = [(p[1] or p[0]).lower() for _, p, *_ in homes]
    sch = [getattr(par.local_authorities, x).council_tax_reduction if x in "scotland wales merton newham kingston_upon_thames westminster".split() else None for x in la]
    X = {k: g(s0, k) for k in ["uc_maximum_amount", "uc_earned_income", "uc_unearned_income", "uc_earned_income_before_work_allowance", "universal_credit_pre_benefit_cap", "universal_credit", "uc_deductions",
                               "uc_benefit_cap_welfare_benefits", "uc_benefit_cap", "uc_childcare_element", "benefit_cap_share_of_year_in_operation", "uc_standard_allowance", "uc_deduction_rate",
                               "council_tax_reduction_working_age_applicable_income", "council_tax_reduction_relevant_universal_credit_payments", "uc_child_element", "council_tax_reduction_working_age_applicable_amount",
                               "council_tax_reduction_pensioner", "council_tax_reduction_universal_credit_award", "claims_universal_credit",
                               "forgoes_universal_credit_for_tax_free_childcare", CTR]}
    own = {k: g(sN, k) for k in ["council_tax_reduction_working_age_applicable_income", "council_tax_reduction_working_age_applicable_amount", "council_tax_reduction_applicable_income", "council_tax_reduction_applicable_amount",
                                 "council_tax_reduction_pensioner", "council_tax_reduction_assessable_capital", CTR]}
    hh = np.array(s0.calculate("council_tax_reduction_maximum_eligible_liability", year), float)
    ndd0, nddN = {}, {}
    for x in ("merton", "newham", "kingston_upon_thames", "westminster"):
        ndd0[x], nddN[x] = g(s0, x + "_council_tax_reduction_non_dep_deductions"), g(sN, x + "_council_tax_reduction_non_dep_deductions")
    ndd0[""], nddN[""] = g(s0, "council_tax_reduction_non_dep_deductions"), g(sN, "council_tax_reduction_non_dep_deductions")
    res = []
    si = par.local_authorities.council_tax_reduction.income_disregards.student_income
    COST, WEEKLY, TOGETHER = float(si.travel_costs + si.books_and_equipment), float(si.loan), float(si.combined_limit)
    UCD, SCD = float(par.dwp.universal_credit.means_test.student_income_disregard), float(par.local_authorities.scotland.council_tax_reduction.means_test.student_income_disregard_without_universal_credit)
    SCOT22 = bool(par.local_authorities.scotland.council_tax_reduction.working_age.in_effect)
    PENNY = float(par.dwp.universal_credit.deductions.minimum_payable)
    for h, (units, place, sav, _) in enumerate(homes):
        x = {k: v[h] for k, v in X.items()}
        o = {k: v[h] for k, v in own.items()}
        grown = units[0][0]
        S = [(a.get("S", {}).get(L, 0), a.get("S", {}).get(G, 0), a.get("S", {}).get(N, 9), a.get("S", {}).get(FP, 1)) for a in grown]
        WW, part, sort = truth
        wpa = sum(min(15, a["widowed_parents_allowance"] / 52) for a in grown)
        A = max(0, p2(x["uc_maximum_amount"] / 12) - p2(round(taper * x["uc_earned_income"] / 12, 4)) - p2(x["uc_unearned_income"] / 12)) if x["claims_universal_credit"] and x["universal_credit_pre_benefit_cap"] > 0 else 0
        other = p2((x["uc_benefit_cap_welfare_benefits"] - x["universal_credit_pre_benefit_cap"]) / 12)

        def cap(aw):
            if aw <= 0 or not np.isfinite(x["uc_benefit_cap"]):
                return 0
            return min(aw, max(0, aw + other - p2(x["uc_benefit_cap"] / 12) - p2(x["uc_childcare_element"] / 12))) * x["benefit_cap_share_of_year_in_operation"]

        debt = p2(round(x["uc_deduction_rate"] * x["uc_standard_allowance"] / 12, 4))
        c, l_a = place
        name = la[h]
        sc = sch[h]
        scot22 = c == "SCOTLAND" and SCOT22
        elements = (x["uc_child_element"] + x["uc_childcare_element"]) / 12 if x["uc_child_element"] > 0 else 0
        base_net = (x["universal_credit"] + x["uc_deductions"]) / 12
        w = "council_tax_reduction_working_age_applicable_"
        lo = "council_tax_reduction_applicable_"
        tariff = 0

        def reduction(k, students=True):
            on = [(l, gr, n) for l, gr, n, f in S if (k + 1 - f) % 12 < n and (l > 0 or gr > 0)] if students else []
            s = sum(max(0, p2(round((l + gr) / n, 6)) - UCD) for l, gr, n in on)
            aw = round(max(0, A - s), 2)
            net = aw - cap(aw)
            paid = net - min(debt, max(0, net - PENNY))
            if sc is None:
                return paid, 0
            nd = lambda t: t[name if l_a else ""][h]
            if aw > 0:
                if x["council_tax_reduction_pensioner"]:
                    return paid, x[CTR] / 12
                if c == "SCOTLAND" and not scot22:
                    return paid, x[CTR] / 12
                if c == "SCOTLAND":
                    if sort == "DOCTORAL":
                        s = sum(max(0, p2(round(gr * (l > 0) / n, 6)) - UCD) if l > 0 else max(0, p2(round(gr / n, 6)) - UCD) for l, gr, n in on)
                    inc, am = x[w + "income"] / 12 - x["council_tax_reduction_relevant_universal_credit_payments"] / 12 + s + min(elements, net), x[w + "amount"] / 12
                elif c == "WALES":
                    inc, am = x[w + "income"] / 12 - base_net + s + net, x[w + "amount"] / 12
                else:
                    inc, am = (x["uc_earned_income_before_work_allowance"] + x["uc_unearned_income"]) / 12 + s + net + tariff, x["uc_maximum_amount"] / 12
                nn = nd(ndd0)
            else:
                if o["council_tax_reduction_pensioner"]:
                    return paid, o[CTR] / 12
                pre = w if c in ("SCOTLAND", "WALES") else lo
                tf = 0 if c in ("SCOTLAND", "WALES") else np.ceil(max(0, o["council_tax_reduction_assessable_capital"] - sc.means_test.tariff_income_threshold) / sc.means_test.tariff_income_step) * MW
                top = hh[h] / 12 * sc.maximum_support_rate

                def own_rules(q):
                    return max(0, top - max(0, o[pre + "income"] / 12 + tf + q - o[pre + "amount"] / 12) * sc.means_test.withdrawal_rate - nd(nddN) / 12)

                if scot22:
                    counted = lambda l, gr: gr * part if sort == "DOCTORAL" or l <= 0 else l
                    return paid, own_rules(sum(max(0, counted(l, gr) / n - SCD * MW) for l, gr, n in on))
                if not students:
                    return paid, own_rules(0)
                if A <= 0:  # no award at any time: the weeks from the first period on
                    on = [(l, gr, 12) for l, gr, n, f in S if n and (l > 0 or gr > 0)]
                d = min(WEEKLY, max(0, TOGETHER - wpa) / max(1, sum(l > 0 for l, gr, n in on)))
                parts = [(min(1, WW / MW / n), ((max(0, (l - COST) / WW - d) + gr / WW) if l > 0 else max(0, gr * part - COST) / WW) * MW) for l, gr, n in on]
                cuts = sorted({0, 1, *(f for f, _ in parts)})
                return paid, sum((hi - lo_) * own_rules(sum(q for f, q in parts if f > lo_)) for lo_, hi in zip(cuts, cuts[1:]))
            top = hh[h] / 12 * sc.maximum_support_rate
            return paid, max(0, top - max(0, inc - am) * sc.means_test.withdrawal_rate - nn / 12)

        plain = 12 * reduction(0, False)[1]
        base_ok = sc is not None and abs(plain - x[CTR]) < .3
        A_keep = A
        if sc is not None and not any(aw for aw in [A]):
            unclaimed_ok = True
        else:
            A = 0
            unclaimed_ok = sc is None or abs(12 * reduction(0, False)[1] - o[CTR]) < .3
            A = A_keep
        WHY.append("" if sc is None or (base_ok and unclaimed_ok) else f"h{h} {place} units {len(units)} kids {len(units[0][1])} adults {[a['age'] for a in grown]} plain {plain:.2f} is {x[CTR]:.2f}; A {A:.2f} own is {o[CTR]:.2f} ok {base_ok} {unclaimed_ok} net {base_net:.2f} max {x['uc_maximum_amount'] / 12:.2f} pens {x['council_tax_reduction_pensioner']} ndd {ndd0[name if l_a else ''][h]:.2f} liab {hh[h]:.2f}")
        both = [reduction(k) for k in range(12)]
        flags = ("c" if any(k["childcare_expenses"] for k in units[0][1]) else "") + ("s" if sav else "") + ("f" if x["forgoes_universal_credit_for_tax_free_childcare"] else "") + ("m" if sum(l > 0 for l, *_ in S) > 1 else "") + ("w" if wpa else "")
        # which periods have an award
        aws = [max(0, A - sum(max(0, p2(round((l + gr) / n, 6)) - UCD) for l, gr, n, f in S if (k + 1 - f) % 12 < n and (l > 0 or gr > 0))) > .004 for k in range(12)]
        kind = ("never" if A <= 0 else "kept" if all(aws) else "some" if any(aws) else "ended") if any((l > 0 or gr > 0) and n for l, gr, n, f in S) else "none"
        res.append((sum(b[0] for b in both), sum(b[1] for b in both), base_ok, unclaimed_ok, flags, kind, sc is not None))
    return res


@pytest.mark.parametrize("year", range(2015, 2031))
def test_law(year):
    """A: only what Universal Credit asks is entered, and the home can be any of TRUTH. B: the truth is entered."""
    homes = draw(year, 220)
    s0, sN, sM, sA = build(homes, year, "others"), build(homes, year, "others", claim=False), build(homes, year, "none"), build(homes, year)
    b = heads(homes)
    g = lambda s, v: np.array(s.calculate(v, year), float)[b]
    ucA, ctrA, ucM, ctrM, ctr0 = g(sA, "universal_credit"), g(sA, CTR), g(sM, "universal_credit"), g(sM, CTR), g(s0, CTR)
    choice = "forgoes_universal_credit_for_tax_free_childcare"
    fA = g(sA, choice)
    out, far = [], []
    for number, truth in enumerate(TRUTH):
        WHY.clear()
        law = oracle(homes, year, s0, sN, truth)
        entered = number in (0, 1 + year % 7, 6)
        if entered:
            sB = build(homes, year, truth=truth)
            ucB, ctrB = g(sB, "universal_credit"), g(sB, CTR)
        seen = [0] * 7
        for h, (lu, lc, ok0, okN, flags, kind, scheme) in enumerate(law):
            if fA[h] or "f" in flags or kind == "none":
                continue
            tag = f"h{h} {homes[h][1]} {kind}{flags} S{[a.get('S') for a in homes[h][0][0][0]]} {truth}"
            seen[0] += 1
            if abs(ucA[h] - lu) > .06 and number == 0:
                seen[1] += 1
                worse = abs(ucA[h] - lu) > abs(ucM[h] - lu) + .02
                far.append((abs(ucA[h] - lu) + 1000 * worse, f"UC{'!' if worse else ''} law {lu:.2f} new {ucA[h]:.2f} main {ucM[h]:.2f} {tag}"))
            if not (scheme and ok0 and okN):
                continue
            doctoral = truth[2] == "DOCTORAL"
            if doctoral and (homes[h][1][0] != "SCOTLAND" or year < 2022):
                continue
            seen[2] += 1
            a, m0 = abs(ctrA[h] - lc), abs(ctr0[h] - lc)
            if a > m0 + .03 and not doctoral:
                seen[3] += 1
                far.append((5000 + a - m0, f"A! law {lc:.2f} new {ctrA[h]:.2f} noapp {ctr0[h]:.2f} main {ctrM[h]:.2f} {tag}"))
            seen[4] += a < m0 - .03
            if entered:
                seen[5] += 1
                e = abs(ctrB[h] - lc)
                if e > .06:
                    seen[6] += 1
                    far.append((e + 3000 * (e > m0 + .03), f"B{'!' if e > m0 + .03 else ''} law {lc:.2f} new {ctrB[h]:.2f} noapp {ctr0[h]:.2f} main {ctrM[h]:.2f} {tag}"))
        out.append(f"{year} {truth} students {seen[0]} ucoff {seen[1]}; ctr checked {seen[2]} A worse {seen[3]} better {seen[4]}; B checked {seen[5]} off {seen[6]}")
    pytest.fail("\n".join(out + [m for _, m in sorted(far, key=lambda x: -x[0])[:7]]))


@pytest.mark.parametrize("year", [2013, 2014, 2016, 2018, 2020, 2021, 2022, 2024, 2025, 2026, 2028, 2031])
def test_hash(year):
    """Every formula variable with no student input: two hex digits each, to set beside main's."""
    homes = draw(year, 88, 5)
    sim = build(homes, year, "none")
    names = sorted(n for n, v in sim.tax_benefit_system.variables.items() if v.formulas and str(v.definition_period).lower().endswith("year"))
    skip = {"uc_student_income", "uc_student_income_reduction", "student_income_ends_uc_award", "council_tax_reduction_working_age_student_income"}
    text, errors = "", []
    for n in names:
        if n in skip:
            continue
        try:
            a = np.array(sim.calculate(n, year))
            a = a.astype(str) if a.dtype.kind in "OSU" else a.astype("float32")
            text += hashlib.md5(a.tobytes()).hexdigest()[:2]
        except Exception as e:
            text += "zz"
            errors.append(n)
    full = hashlib.md5(text.encode()).hexdigest()[:8]
    pytest.fail(f"H{year} n={len(names) - len(skip & set(names))} err={len(errors)} {full}\n" + "\n".join(f"h{year}:{i // 380:02d}:" + text[i:i + 380] for i in range(0, len(text), 380)))
