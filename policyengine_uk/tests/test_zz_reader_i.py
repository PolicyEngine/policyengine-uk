"""Throwaway comparison table. Not for merging."""
import base64, hashlib, json, random, zlib
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.simulation import CountryTaxBenefitSystem
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
OFF = "gov.contrib.policyengine.disable_simulated_benefits"
AB = "gov.contrib.abolish_domestic_rates"
def person(r, age, mode):
    p = {"age": age}
    if 18 <= age < 80 and r.random() < .5:
        p["employment_income"] = r.choice([0, 3000, 9000, 14000, 14000, 22000, 45000, r.randint(1, 40000)])
        p["weekly_hours"] = r.choice([0, 12, 16, 35])
    if age >= 18 and r.random() < .15: p["self_employment_income"] = r.choice([-6000, 0, 8000])
    if age >= 66: p["state_pension_reported"] = r.choice([0, 6000, 11500])
    if age >= 50 and r.random() < .3: p["private_pension_income"] = r.choice([0, 5000, 20000])
    if age >= 18:
        if r.random() < .3: p["council_tax_benefit_reported"] = r.choice([-60, 0, 250, 700, 1500])
        if r.random() < .35:
            p["housing_benefit_reported"] = r.choice([-20, 0, 360, 900, 2000])
            p["housing_benefit_report_is_rate_rebate_only"] = r.random() < .7
        if r.random() < .4: p["universal_credit_reported"] = r.choice([0, .01, 1500, 5000, 9000, 15000])
        if r.random() < .06: p["has_other_lone_pensioner_allowance_disregard"] = True
    return p
def build(r, n, year, mode):
    P, B, H = {}, {}, {}
    for h in range(n):
        mem = []; nf = 1 if r.random() < .7 else 2
        for f in range(nf):
            m = []; first = r.choice([19, 24, 35, 45, 66, 69, 70, 71, 75, 82, r.randint(18, 90)])
            ages = [first] + ([max(18, first + r.randint(-8, 8))] if r.random() < .35 else []) + [r.randint(0, 18) for _ in range(r.choice([0, 0, 0, 1, 2, 3]))]
            for j, a in enumerate(ages):
                k = f"h{h}f{f}p{j}"; P[k] = person(r, a, mode); m.append(k)
            B[f"h{h}f{f}"] = u = {"members": m, "would_claim_uc": r.random() < .8, "would_claim_universal_credit_rate_relief": r.random() < .9}
            if nf == 2: u["share_of_domestic_rates"] = .5
            else: u["share_of_domestic_rates"] = 1
            if mode == 2:
                u["universal_credit"] = r.choice([0, 0, 1500, 6000, 12000]); u["housing_benefit"] = r.choice([0, 0, 360, 200, 3000])
            mem += m
        H[f"h{h}"] = {"members": mem, "region": "NORTHERN_IRELAND" if h % 6 else r.choice(["LONDON", "WALES", "SCOTLAND", "NORTH_EAST"]),
            "domestic_rates": r.choice([1200, 1200, 0, 640.55, 2400, -80]), "tenure_type": r.choice(["OWNED_OUTRIGHT", "RENT_PRIVATELY", "RENT_FROM_COUNCIL"]),
            "qualifies_for_domestic_rates_disabled_persons_allowance": r.random() < .15, "would_claim_lone_pensioner_allowance": r.random() < .9}
        if H[f"h{h}"]["tenure_type"] != "OWNED_OUTRIGHT": H[f"h{h}"]["rent"] = r.choice([3000, 7000])
    return P, B, H
@pytest.mark.parametrize("part", range(4))
def test_t(part):
    known = set(CountryTaxBenefitSystem().variables); branch = "domestic_rates_payable" in known
    rows, gb, bad, msgs, n, ent, n2, bad2 = [], [], 0, [], 0, 0, 0, 0
    for year in range(2015 + part, 2031, 4):
        for mode in (0, 1, 2):
            r = random.Random(year * 41 + mode); P, B, H = build(r, 36, year, mode)
            f = lambda d: {k: {a: (v if a == "members" else {2025: v, year: v} if a.endswith("_reported") else {year: v}) for a, v in x.items() if a == "members" or a in known} for k, x in d.items()}
            for ab in (0, 1):
                ref = {}
                if mode == 1: ref[OFF] = True
                if ab: ref[AB] = {f"{year}-01-01.{year}-12-31": True}
                if year % 5 == 0: ref["gov.hmrc.income_tax.rates.uk[0].rate"] = {f"{year}-01-01.{year}-12-31": .25}
                s = Simulation(situation=dict(people=f(P), benunits=f(B), households=f(H)), reform=ref or None)
                c = lambda v: np.asarray(s.calculate(v, year), float)
                gross = np.array([x["domestic_rates"] for x in H.values()], float)
                pay = c("domestic_rates_payable") if branch else gross * (1 - ab)
                A = c("household_net_income") + pay; X = c("hbai_household_net_income_before_reset_to_zero") + pay
                S = c("gov_tax") + 3 * c("household_tax") + 5 * c("pre_budget_change_household_tax") - 9 * pay
                G = c("gov_balance") - pay
                bu = list(B); own = [b.split("f")[0] for b in bu]; ctb = c("council_tax_benefit")
                for i, h in enumerate(H):
                    row = [year, mode, ab, i, round(A[i], 1), round(X[i] - A[i], 1), round(S[i], 0), round(G[i], 0)]
                    rows.append(row)
                    if not i % 6: gb.append([round(z) for z in row])
                if branch and ab:
                    for i, (h, x) in enumerate(H.items()):
                        reps = [sum(P[m].get("council_tax_benefit_reported", 0) for m in B[b]["members"]) for b in bu if b.split("f")[0] == h]
                        got = sum(z for z, o in zip(ctb, own) if o == h)
                        if i % 6 == 0: continue
                        n2 += 1; gone = 0 if mode == 1 and year >= 2025 else min(max(0, x["domestic_rates"]), sum(max(0, z) for z in reps))
                        if abs(got - (sum(reps) - gone)) > .02 or abs(pay[i]) > .001:
                            bad2 += 1
                            if len(msgs) < 4: msgs.append(f"BAD2 {year} {mode} {h} bill {x['domestic_rates']} reps {reps} got {got:.2f} pay {pay[i]:.2f} members {[[ (P[m]['age'], P[m].get('council_tax_benefit_reported')) for m in B[b]['members']] for b in bu if b.split('f')[0] == h]} {x['tenure_type']}")
                if branch and not ab:
                    v = {x: dict(zip(bu, c(x))) for x in ["is_uc_entitled", "universal_credit", "universal_credit_pre_benefit_cap", "uc_benefit_cap_reduction_after_floor", "housing_benefit", "uc_earned_income_before_work_allowance", "uc_work_allowance", "uc_unearned_income", "uc_maximum_amount", "council_tax_benefit"]}
                    cb = dict(zip(P, c("is_child_benefit_payable_for_person"))) ; wcb = dict(zip(bu, c("would_claim_child_benefit")))
                    for i, (h, x) in enumerate(H.items()):
                        if i % 6 == 0: continue
                        n += 1; bill = max(0, x["domestic_rates"]); left = bill * (.75 if x["qualifies_for_domestic_rates_disabled_persons_allowance"] else 1)
                        base = left; cover = paid = rep = 0
                        for b in [b for b in bu if b.split("f")[0] == h]:
                            u = B[b]; reb = sum(max(0, P[m].get("housing_benefit_reported", 0)) for m in u["members"] if P[m].get("housing_benefit_report_is_rate_rebate_only"))
                            if mode == 0 or (mode == 1 and year < 2025): hb = v["housing_benefit"][b]; ok = v["is_uc_entitled"][b]; aw = v["universal_credit_pre_benefit_cap"][b] - v["uc_benefit_cap_reduction_after_floor"][b]
                            elif mode == 1: hb = sum(P[m].get("housing_benefit_reported", 0) for m in u["members"]); aw = sum(P[m].get("universal_credit_reported", 0) for m in u["members"]); ok = aw > 0
                            else: hb = u["housing_benefit"]; aw = u["universal_credit"]; ok = aw > 0
                            rel = 0
                            if year >= 2018 and ok and hb <= 0 and reb <= 0 and u["would_claim_universal_credit_rate_relief"]:
                                inc = max(0, v["uc_earned_income_before_work_allowance"][b] - v["uc_work_allowance"][b] / 2) + v["uc_unearned_income"][b] + aw
                                rel = max(0, base * u["share_of_domestic_rates"] - .15 * max(0, inc - v["uc_maximum_amount"][b])); ent += rel > 0
                            t = max(0, v["council_tax_benefit"][b]); rep += t; cover += max(rel, t) + reb
                            if mode == 2 or (mode and year >= 2025): paid += min(max(0, hb), reb)
                        L = max(0, left - cover); m = x["members"]
                        ign = {a: P[a]["age"] < 18 or P[a].get("has_other_lone_pensioner_allowance_disregard", False) or bool(cb[a] and wcb[a.split("p")[0]]) for a in m}
                        if x["would_claim_lone_pensioner_allowance"] and any(P[a]["age"] >= 70 and all(ign[o] for o in m if o != a) for a in m): L *= .8
                        want = min(bill, L + rep + paid)
                        if abs(want - pay[i]) > .02:
                            bad += 1
                            if len(msgs) < 3: msgs.append(f"BAD {year} {mode} {h} want {want:.2f} got {pay[i]:.2f} L={L:.1f} rep={rep:.0f} paid={paid:.0f} " + json.dumps([x, {b: {k: z for k, z in B[b].items()} for b in bu if b.split('f')[0] == h}, {a: P[a] for a in m}]).replace('"', '')[:900])
    s = base64.b85encode(zlib.compress(json.dumps(rows, separators=(",", ":")).encode(), 9)).decode()
    # keep only a digest for each home beside a short sum, so the table stays small
    comp = zlib.compress(np.array([[int(round(y * 10)) if j < 6 else int(y) for j, y in enumerate(q) if j > 3] for q in rows], dtype=np.int32).T.tobytes(), 9)
    e = base64.b85encode(comp).decode()
    out = [f"SUM{part} branch={branch} n={n} relief_families={ent} bad={bad} n2={n2} bad2={bad2} gb={len(gb)} {hashlib.sha256(repr(gb).encode()).hexdigest()[:12]} rows={len(rows)} chars={len(e)}"] + msgs
    if len(e) < 9400: out += [f"R{part}:{i:03d}:{e[j:j+380]}" for i, j in enumerate(range(0, len(e), 380))]
    pytest.fail("\n".join(out), pytrace=False)
