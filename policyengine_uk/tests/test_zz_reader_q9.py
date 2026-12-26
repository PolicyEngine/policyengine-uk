"""Throwaway comparison, not for merging."""
import hashlib, random
import numpy as np, pytest
from policyengine_uk import Simulation, CountryTaxBenefitSystem

X = "coronavirus_critical_worker_extra_income"
NEW = X in CountryTaxBenefitSystem().variables
TFC, WO, EXT, UNI = "tax_free_childcare", "tax_free_childcare_without_universal_credit", "extended_childcare_entitlement", "universal_childcare_entitlement"
PERSON = [TFC, WO, "extended_childcare_entitlement_work_condition", "tax_free_childcare_work_condition", "tax_free_childcare_meets_income_requirements", "extended_childcare_entitlement_meets_income_requirements", "tax_free_childcare_regarded_as_in_paid_work", "adjusted_net_income", "income_tax", "is_claimant_or_partner"]
UNIT = [EXT, UNI, "universal_credit", "child_benefit", "tax_free_childcare_eligible_declaration_periods", "targeted_childcare_entitlement", "council_tax_benefit", "working_tax_credit", "child_tax_credit"]
REG = ["LONDON", "SOUTH_EAST", "NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
KIDS = [(3, 115, False, 3), (3, 115, True, 3), (2, 615, False, 2), (2, 1015, False, 1), (6, 115, False, 0), (11, 115, False, 0), (16, 115, True, 0), (12, 115, False, 0)]


def draw(rng, n, year, roles):
    people, units, homes, facts = {}, {}, {}, []
    for h in range(n):
        mem = []
        for b in range(rng.choice([1, 1, 2])):
            ids, info = [], dict(home=h, adults=[], kids=[], region=REG[h % 6])
            for a in range(rng.choice([1, 2])):
                pay = rng.choice([0, 9_000, 30_000, 60_000, 95_000, 100_000, 105_000, 110_000, 120_000, 150_000, 151_000, 170_000])
                extra = rng.choice([0, 0, 2_000, 5_000, 10_000, 20_000, 50_000, 60_000, -4_000])
                grown = rng.randint(25, 60)
                d = dict(age=grown, employment_income=pay, self_employment_income=rng.choice([0, 0, 0, 12_000, -6_000]),
                    private_pension_income=rng.choice([0, 0, 0, 8_000]), dividend_income=rng.choice([0, 0, 0, 4_000]),
                    savings_interest_income=rng.choice([0, 0, 1_000]), property_income=rng.choice([0, 0, 0, 7_000]),
                    gift_aid=rng.choice([0, 0, 0, 800]), personal_pension_contributions=rng.choice([0, 0, 0, 4_000]),
                    employee_pension_contributions=rng.choice([0, 0, 0, 3_000]), is_disabled_for_benefits=False, childcare_expenses=0,
                    carers_allowance=rng.choice([0] * 7 + [3_500]), date_of_birth=(year - grown) * 10_000 + 610)
                if roles: d["is_claimant_or_partner"] = True
                p = f"h{h}b{b}a{a}"; people[p] = d; ids.append(p); info["adults"].append((p, extra))
            for c in range(rng.choice([1, 1, 2, 3])):
                age, md, dis, terms = rng.choice(KIDS)
                spend = rng.choice([0, 3_000, 10_000, 20_000, 45_000])
                p = f"h{h}b{b}c{c}"
                # born so that they are this age on 6 April
                by = year - age - (1 if md > 406 else 0)
                people[p] = dict(age=year - by - (md > 1006), date_of_birth=by * 10_000 + md, childcare_expenses=spend, is_disabled_for_benefits=dis, employment_income=0)
                if roles: people[p]["is_claimant_or_partner"] = False
                ids.append(p); info["kids"].append((p, age, dis, terms, spend))
            units[f"h{h}b{b}"] = dict(members=ids, claims_universal_credit=rng.random() < 0.2)
            mem += ids; facts.append(info)
        homes[f"h{h}"] = dict(members=mem, region=REG[h % 6], rent=rng.choice([0, 12_000]))
    return dict(people=people, benunits=units, households=homes), facts


def keyed(s, year, extra=None):
    out = {g: {n: {k: v if k == "members" else {year: v} for k, v in d.items()} for n, d in items.items()} for g, items in s.items()}
    for n, v in (extra or {}).items():
        out["people"][n][X] = {year: v}
    return out


def calc(s, year, extra=None, reform=None):
    sim = Simulation(situation=keyed(s, year, extra), reform=reform)
    r = {v: np.asarray(sim.calculate(v, year)).astype(float) for v in PERSON + UNIT}
    r["net"] = np.asarray(sim.calculate("household_net_income", year)).astype(float)
    return r, sim


def digest(r):
    return hashlib.sha256(b"".join(np.round(r[k], 2).tobytes() + b"|" for k in sorted(r))).hexdigest()[:10]


@pytest.mark.parametrize("year,seed,roles", [(2020, s, s % 4 != 3) for s in range(1, 17)])
def test_drawn(year, seed, roles):
    s, facts = draw(random.Random(3560 + seed), 230, year, roles)
    base, _ = calc(s, year)
    line = [f"{year} seed {seed} roles {roles}: base digest {digest(base)} tfc {base[TFC].sum():.2f} ext {base[EXT].sum():.2f} uni {base[UNI].sum():.2f}"]
    if NEW:
        extra = {p: x for f in facts for p, x in f["adults"]}
        extra.update({k[0]: 0 for f in facts for k in f["kids"]})
        got, _ = calc(s, year, extra)
        if year != 2020:
            line.append(f"  with extra: digest {digest(got)}")
        else:
            up, _ = calc(s, year, None, {"gov.hmrc.tax_free_childcare.income.income_limit": {"2020-01-01.2021-12-31": 150_000}, "gov.dfe.extended_childcare_entitlement.income.limit": {"2020-01-01.2021-12-31": 150_000}})
            row = {p: i for i, p in enumerate(s["people"])}
            term = 15 * 38 * 5.88 / 3
            wrong, n1, n2, lost, gap = [], 0, 0, [], [0, 0]
            usual = base['is_claimant_or_partner']
            for u, f in enumerate(facts):
                needT = needH = False; okT = okH = True
                for p, x in f["adults"]:
                    if not base["is_claimant_or_partner"][row[p]] and roles: raise AssertionError("role")
                    a = base["adjusted_net_income"][row[p]]; d = s["people"][p]
                    if a <= 100_000: continue
                    earn = max(d["employment_income"], 0) + max(d["self_employment_income"], 0)
                    e = x if 0 < x <= earn else 0
                    needT = needH = True
                    okT &= a <= 150_000 and a - e <= 100_000 and e > 0
                    okH &= a <= 150_000 and e > (a - 100_000) / 2
                kids = [row[k[0]] for k in f["kids"]]
                if not needT: xt = {v: [base[v][i] for i in kids] for v in (TFC, WO)}; xe, xu = base[EXT][u], base[UNI][u]
                else:
                    xt = {}
                    for v in (TFC, WO):
                        xt[v] = []
                        for k, i in zip(f["kids"], kids):
                            full = up[v][i] if okT else 0
                            if full > 0 and k[1] in (11, 16):
                                m = 2 if k[2] else 1
                                full = min(k[4] * .2 * 47 / 368, 2_000 * m * 48 / 368)
                            else: full *= .75
                            xt[v].append(full)
                    if okH and up[EXT][u] > 0.005:
                        xe = sum(min(k[3], 2) for k in f["kids"]) * term
                    else: xe = 0
                    xu = base[UNI][u]
                n1 += needT and okT and sum(xt[TFC]) > 0; n2 += needH and xe > 0
                g = [got[TFC][i] for i in kids]; w = [got[WO][i] for i in kids]
                if sum(g) < sum(base[TFC][i] for i in kids) - .01 or got[EXT][u] < base[EXT][u] - .01: lost.append(u)
                if max(abs(a - b) for a, b in zip(g + w, xt[TFC] + xt[WO])) > .02 or abs(got[EXT][u] - xe) > .02 or abs(got[UNI][u] - xu) > .02:
                    if any(not usual[row[p]] for p, _ in f['adults']):
                        gap[int(abs(sum(g) - sum(base[TFC][i] for i in kids)) > .01 or abs(got[EXT][u] - base[EXT][u]) > .01)] += 1; continue
                    wrong.append((u, [round(z, 2) for z in g], [round(z, 2) for z in xt[TFC]], round(got[EXT][u], 2), round(xe, 2), round(got[UNI][u], 2), round(xu, 2), [(base["adjusted_net_income"][row[p]], x, {k: v for k, v in s["people"][p].items() if v and k not in ("date_of_birth", "is_claimant_or_partner")}) for p, x in f["adults"]], f["kids"], f["region"]))
            moved = {v: int((np.abs(got[v] - base[v]) > .005).sum()) for v in got if (np.abs(got[v] - base[v]) > .005).any()}
            line.append(f"  families {len(facts)} wrong {len(wrong)}; age-gap couples without roles: as main {gap[0]}, moved {gap[1]}; exception pays tfc {n1}, hours {n2}; lost {len(lost)}; net falls {int((got['net'] < base['net'] - .01).sum())}; moved {moved}")
            line += [f"   WRONG {w}" for w in wrong[:4]]
    pytest.fail("\n".join(line), pytrace=False)


def fam(*people, **unit):
    return people, unit


def test_named():
    if not NEW: pytest.skip("main")
    y = 2020
    k = dict(age=3, date_of_birth=20170115, childcare_expenses=10_000)
    old = dict(age=11, date_of_birth=20090115, childcare_expenses=10_000)
    w = {"age": 35, "employment_income": 110_000, X: 15_000}
    lines = []

    def show(label, families, act=None, **kw):
        people, units, homes = {}, {}, {}
        for h, ppl in enumerate(families):
            ids = [f"p{h}_{i}" for i in range(len(ppl))]
            for n, d in zip(ids, ppl): people[n] = {a: {y: b} for a, b in d.items()}
            units[f"u{h}"] = {"members": ids}; homes[f"h{h}"] = {"members": ids, "region": {y: "LONDON"}}
        sit = dict(people=people, benunits=units, households=homes)
        if "axes" in kw: sit["axes"] = kw.pop("axes")
        try:
            sim = Simulation(situation=sit, **kw)
            if act: sim = act(sim) or sim
            r = [np.round(np.asarray(sim.calculate(v, y, map_to="benunit")).astype(float), 2).tolist() for v in (TFC, EXT, "adjusted_net_income")]
        except Exception as e:
            r = f"{type(e).__name__}: {str(e)[:200]}"
        lines.append(f"{label}: {r}")

    show("a worker alone, no roles", [[w, k]])
    show("b clone", [[w, k]], act=lambda s: s.clone())
    show("c branch", [[w, k]], act=lambda s: s.get_branch("zz"))
    grown = {"age": 20, "employment_income": 9_000}
    stud = {"age": 19, "employment_income": 0, "current_education": "TERTIARY"}
    mum = {**w, "age": 48}
    show("d mother 48 and grown son 20, no roles", [[mum, grown, k]])
    show("e same, son marked false", [[mum, {**grown, "is_claimant_or_partner": False}, k]])
    show("f same marked, clone", [[mum, {**grown, "is_claimant_or_partner": False}, k]], act=lambda s: s.clone())
    show("g mother and student 19, no roles", [[mum, stud, k]])
    show("h mother 60,000, son 23 on 110,000 with 15,000 extra, no roles", [[{"age": 48, "employment_income": 60_000}, {**w, "age": 23}, k]])
    show("i beside a home that enters roles", [[w, k], [{"age": 40, "employment_income": 60_000, "is_claimant_or_partner": True}, {**k, "is_claimant_or_partner": False}]])
    show("j worker couple, one role entered true", [[{**w, "is_claimant_or_partner": True}, {"age": 34, "employment_income": 30_000}, k]])
    show("k axis on pay 90,000 to 170,000, extra 45,000", [[{"age": 35, X: 45_000}, k]], axes=[[dict(name="employment_income", min=90_000, max=170_000, count=9, period=y)]])
    show("l axis, grown son marked false", [[{"age": 48, X: 15_000}, {**grown, "is_claimant_or_partner": False}, k]], axes=[[dict(name="employment_income", min=105_000, max=115_000, count=3, period=y)]])
    show("m child of 11", [[w, old]])
    show("n child of 11, one quarter entered? age share 0.5", [[w, {**k, "tax_free_childcare_child_share_of_year": 0.5}]])
    show("o pay 145,000 with 10,000 taxable basic income", [[{**w, "employment_income": 145_000, X: 50_000}, k]])
    ubi = {"gov.contrib.ubi_center.basic_income.amount.flat": {"2020-01-01.2020-12-31": 100}, "gov.contrib.ubi_center.basic_income.interactions.include_in_taxable_income": {"2020-01-01.2020-12-31": True}}
    show("o1 taxable basic income 100 a week, pay 110,000", [[w, k]], reform=ubi)
    show("o2 same, pay 148,000, extra 60,000", [[{**w, "employment_income": 148_000, X: 60_000}, k]], reform=ubi)
    show("o1z as o1 without the extra", [[{**w, X: 0}, k]], reform=ubi)
    show("o2z as o2 without the extra", [[{**w, "employment_income": 148_000, X: 0}, k]], reform=ubi)
    show("o3 same, pay 98,000, extra 15,000", [[{**w, "employment_income": 98_000}, k]], reform=ubi)
    show("l2 axis, grown son false and mother true", [[{"age": 48, X: 15_000, "is_claimant_or_partner": True}, {**grown, "is_claimant_or_partner": False}, k]], axes=[[dict(name="employment_income", min=105_000, max=115_000, count=3, period=y)]])
    show("l3 no axis, ordinary mother on 60,000, only the son's role false", [[{"age": 48, "employment_income": 60_000}, {**grown, "is_claimant_or_partner": False}, k]])
    show("p extra larger than pay, pension tops up", [[{"age": 40, "employment_income": 40_000, "private_pension_income": 70_000, X: 40_000}, k]])
    show("q self-employed 110,000, 15,000 extra", [[{"age": 40, "self_employment_income": 110_000, X: 15_000}, k]])
    show("r state pensioner worker 67 grandparent", [[{"age": 67, "employment_income": 100_000, "state_pension_reported": 9_000, X: 15_000}, k]])
    show("s after set_input of pay to 149,999.99", [[{**w, X: 50_000}, k]], act=lambda s: s.set_input("employment_income", y, np.array([149_999.99, 0])))
    show("t salary 104,000, workplace pension 4,000, extra 1,000", [[{**w, "employment_income": 104_000, "employee_pension_contributions": 4_000, X: 1_000}, k]])
    show("u benefits in kind 6,000 on 97,000, extra 5,000", [[{**w, "employment_income": 97_000, "benefits_in_kind": 6_000, X: 5_000}, k]])
    pytest.fail("\n".join(lines), pytrace=False)
