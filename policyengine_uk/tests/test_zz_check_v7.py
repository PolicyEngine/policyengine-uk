"""Throwaway: student loan repayments worked out apart from the model's formula."""
import random
import numpy as np, pytest
from policyengine_uk import Simulation, CountryTaxBenefitSystem
from policyengine_uk.utils.single_precision import whole_pence

PLANS = ["PLAN_1", "PLAN_2", "PLAN_4", "PLAN_5", "POSTGRADUATE"]
T1 = dict(zip(range(2015, 2027), (17335, 17495, 17775, 18330, 18935, 19390, 19895, 20195, 22015, 24990, 26065, 26900)))
T2 = dict(zip(range(2015, 2027), (21000, 21000, 21000, 25000, 25725, 26575, 27295, 27295, 27295, 27295, 28470, 29385)))
T4 = {2021: 25000, 2022: 25375, 2023: 27660, 2024: 31395, 2025: 32745, 2026: 33795}
FILED, P60, CH = "files_tax_return", "student_loan_payroll_deductions", "owned_company_intermediary_earnings_chapter"
REGIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "SOUTH_WEST"]
UN = ("taxable_property_income", "taxable_savings_interest_income", "taxable_dividend_income", "taxable_miscellaneous_income")
EXEMPT = {2015: 11100, 2016: 11100, 2017: 11300, 2018: 11700, 2019: 12000, 2020: 12300, 2021: 12300, 2022: 12300, 2023: 6000}
NAMES = "employment_income taxable_employment_income trade_loss_relief_against_general_income state_pension carers_allowance carer_support_payment scottish_carer_supplement widowed_parents_allowance total_income pension_annual_allowance_chargeable_amount personal_allowance CB_HITC student_loan_repaid_through_tax_return student_loan_repayment".split() + list(UN)
NEW = FILED in CountryTaxBenefitSystem().variables
allowance = lambda y: 0 if y < 2017 else 1000 if y < 2027 else 3000
lodger_limit = lambda y: 4250 if y < 2016 else 7500
cap = lambda y: 100000 if y <= 2022 else 150000 if y == 2023 else None


def adult(r, y, lo, hi):
    m = lambda a, b: round(r.uniform(a, b), 2)
    N, p = r.random, {"age": r.randint(lo, hi)}
    if N() < 0.9:
        p["student_loan_plan"] = r.choice(PLANS)
    old = p["age"] >= 66
    if N() < (0.4 if old else 0.85):
        p["employment_income"] = r.choice([m(200, 25000), m(20000, 45000), m(25000, 60000), m(25000, 60000), m(50000, 160000), 36000.0])
    pay = p.get("employment_income", 0)
    if N() < 0.05:
        p[r.choice(["statutory_maternity_pay", "statutory_sick_pay", "statutory_paternity_pay"])] = m(100, 6000)
    u = N()
    if u < 0.12:
        p["self_employment_income"] = r.choice([m(1, 1500), allowance(y), allowance(y) + 0.01, m(1000, 45000), m(20000, 120000)])
        if N() < 0.3:
            p["capital_allowances"] = m(100, 6000)
    elif u < 0.2:
        p["trading_loss"] = m(100, 40000)
    elif u < 0.27:
        p["self_employment_gross_receipts"] = r.choice([m(100, 5000), allowance(y), allowance(y) + 1, m(1000, 60000)])
    if old and N() < 0.85:
        p["state_pension_reported"] = m(2000, 11500)
    if N() < (0.7 if old else 0.12):
        p["private_pension_income"] = m(300, 60000)
    if N() < 0.45:  # rent and tips together
        p["property_income"] = r.choice([m(1, 2499), m(1, 2499), m(500, 2000), 1250.0, 2500.0, 2499.99, -m(100, 3000), m(2000, 6000)])
        p["miscellaneous_income"] = r.choice([m(1, 2499), m(500, 2000), 1250.0, 1249.99, 1249.0, 0.01, 2500.0, m(2000, 6000)])
        if N() < 0.2:
            p["miscellaneous_income"] = round(max(0.01, 2500 - max(p["property_income"], 0) + r.choice([-0.01, 0, 0.01])), 2)
        if N() < 0.25 and p["property_income"] > 0:
            p["property_finance_costs"] = round(p["property_income"] * r.uniform(0.1, 1.2), 2)
    elif N() < 0.2:
        p[r.choice(["property_income", "miscellaneous_income"])] = r.choice([m(1, 2499), 2500.0, 2500.01, m(2000, 30000)])
    if p.get("property_income", 0) > 0 and N() < 0.2:
        p["property_rental_income"] = round(p["property_income"] + r.choice([m(0, 3000), m(4000, 14000)]), 2)
    for name, q in dict(savings_interest_income=0.25, dividend_income=0.2, other_investment_income=0.04).items():
        if N() < q:
            p[name] = r.choice([m(1, 2500), 1999.99, 2000.01, 9999.99, 10000.0, m(2000, 12000), m(2000, 50000)])
    for name, q in dict(personal_pension_contributions=0.2, employee_pension_contributions=0.2, pension_contributions_via_salary_sacrifice=0.12, employer_pension_contributions=0.12).items():
        if N() < q:
            p[name] = r.choice([m(50, 5000), m(1000, 30000), 2000.01, m(20000, 90000)])
    if p.get("pension_contributions_via_salary_sacrifice", 0) > pay:
        del p["pension_contributions_via_salary_sacrifice"]
    if N() < 0.06 and pay > 6000:
        p["payroll_giving"] = m(20, 2900)
    if N() < 0.15 and pay > 12000:
        p["employment_expenses"] = r.choice([2500.0, 2500.01, m(100, 2500), m(100, 11000)])
    for name, q, a in (("esa_contrib_reported", 0.04, [m(50, 5000)]), ("jsa_contrib_reported", 0.04, [m(50, 3000)]), ("capital_gains", 0.06, [m(0, 20000), EXEMPT.get(y, 3000), EXEMPT.get(y, 3000) + 1]), ("sublet_income", 0.06, [lodger_limit(y), lodger_limit(y) + 1, m(2000, 12000)]), ("company_car_benefit", 0.05, [m(500, 9000)]), ("gift_aid", 0.05, [m(10, 4000)]), ("care_hours", 0.05, [40]), ("student_loan_balance", 0.1, [m(1, 3000), m(1000, 60000)])):
        if N() < q:
            p[name] = float(r.choice(a))
    if N() < 0.05 and pay:
        p[CH] = r.choice(["CHAPTER_8", "CHAPTER_9", "CHAPTER_10"])
    if N() < 0.12:
        p[FILED] = N() < 0.75
    if N() < 0.12:
        p[P60] = r.choice([0.0, m(1, 3000), m(1, 3000), -1.0])
    return p


def draw(y, n, seed):
    r = random.Random(seed + y)
    homes = []
    for _ in range(n):
        kids = [{"age": r.randint(0, 15)} for _ in range(r.randint(0, 3))]
        a = lambda lo, hi: adult(r, y, lo, hi)
        kind = r.choice(["one", "couple", "grown", "two", "old"])
        units = {"one": lambda: [[a(18, 65), *kids]], "couple": lambda: [[a(20, 65), a(20, 70), *kids]], "grown": lambda: [[a(42, 65), a(42, 65)], [a(18, 28)], [a(18, 28)]],
                 "two": lambda: [[a(20, 50), a(20, 50), *kids], [a(20, 60), a(20, 60)]], "old": lambda: [[a(66, 90), a(60, 90)]]}[kind]()
        homes.append((r.choice(REGIONS), units))
    return homes


e, sav, div, rent, tips = "employment_income", "savings_interest_income", "dividend_income", "property_income", "miscellaneous_income"


def limits(y):
    """Each reason to file, under and over its amount, with £6,000 of other income."""
    aa = 40000 if y < 2023 else 60000
    x, a, l = EXEMPT.get(y, 3000), allowance(y), lodger_limit(y)
    more = {div: 6000}
    er = lambda v: {"employer_pension_contributions": v, "unused_pension_annual_allowance": 0}
    L = [
        ("rent", {rent: 2500, **more}, {rent: 2500.01, **more}, 1), ("gross rent", {rent: 2100, "property_rental_income": 10000, **more}, {rent: 2100, "property_rental_income": 10000.01, **more}, 1),
        ("lodger", {"sublet_income": l, **more}, {"sublet_income": l + 1, **more}, 1), ("savings", {sav: 9999.99}, {sav: 10000}, 1), ("dividends", {div: 9999.99}, {div: 10000}, 1),
        ("both", {sav: 4000, div: 5999.99}, {sav: 4000, div: 6000}, 1), ("tips", {tips: 2499.99, **more}, {tips: 2500, **more}, 1),
        ("sum 1", {rent: 1250, tips: 1249, **more}, {rent: 1250, tips: 1250, **more}, 1), ("sum 2", {rent: 2499.99, tips: 0, **more}, {rent: 2499.99, tips: 0.01, **more}, 1),
        ("sum 3", {rent: 2500, tips: 0, **more}, {rent: 2500, tips: 0.01, **more}, 1), ("sum 4", {rent: 0.01, tips: 2499.98, **more}, {rent: 0.01, tips: 2499.99, **more}, 1),
        ("loss 1", {rent: -5000, tips: 2499.99, **more}, {rent: -5000, tips: 2500, **more}, 1), ("loss 2", {rent: 2499, tips: -10, **more}, {rent: 2501, tips: -10, **more}, 1),
        ("sum lodger", {"sublet_income": l, tips: 2499, **more}, {"sublet_income": l, tips: 2500, **more}, 1),
        ("job expenses", {"employment_expenses": 2500, **more}, {"employment_expenses": 2500.01, **more}, y <= 2027), ("gains", {"capital_gains": x, **more}, {"capital_gains": x + 1, **more}, 1),
        ("receipts", {"self_employment_gross_receipts": a, **more}, {"self_employment_gross_receipts": a + 1, **more}, 1), ("profit", {"self_employment_income": a, "capital_allowances": a, **more}, {"self_employment_income": a + 1, "capital_allowances": a + 1, **more}, 1),
        ("loss", {"trading_loss": 0, **more}, {"trading_loss": 1, **more}, 1), ("chapter 9", {CH: "CHAPTER_9", **more}, {CH: "CHAPTER_8", **more}, 1), ("chapter 10", {CH: "NONE", **more}, {CH: "CHAPTER_10", **more}, 1),
        ("entry", {FILED: False, **more}, {FILED: True, **more}, 1),
    ]
    if y >= 2016:
        L.append(("annual allowance", {**er(aa), **more}, {**er(aa + 1), **more}, 1))
    if cap(y):
        L.append(("total income", {e: cap(y) - 6000, **more}, {e: cap(y) - 5999, **more}, 1))
        L.append(("total income 2", {e: cap(y) - 5000, "employment_expenses": 1000, div: 5000}, {e: cap(y) - 5000, "employment_expenses": 1000, div: 5001}, 1))
    if y == 2015:
        L.append(("state pension", {e: 0, "age": 70, "state_pension": 10600, sav: 9000}, {e: 0, "age": 70, "state_pension": 10601, sav: 9000}, 1))
    out = []
    for k, (label, under, over, files) in enumerate(L):
        for j, (inputs, f) in enumerate(((under, 0), (over, int(files)), ({**over, FILED: False} if label != "entry" else over, int(files)))):
            plan = [q for q in PLANS if y >= 2021 or q != "PLAN_4"][(k + y) % (5 if y >= 2021 else 4)]
            out.append((REGIONS[k % 5], [[{"age": 40, "student_loan_plan": plan, e: 45000, **inputs, "#": (label, j, f)}]]))
    for add, f in ((0, 0), (200, int(y <= 2023))):  # Child Benefit charge
        out.append((REGIONS[1], [[{"age": 40, "student_loan_plan": "PLAN_1", e: 44000 + add, div: 6000, "#": ("child benefit", add, f)}, {"age": 5}]]))
    return out


def situation(homes, years, only=None):
    """``only`` gives the one year that holds each person's entries."""
    P, B, H, people = {}, {}, {}, []
    for i, (region, units) in enumerate(homes):
        everyone = []
        lets = [p for unit in units for p in unit if p.get("sublet_income", 0) > 0]
        for p in lets:
            p["@"] = min(len(lets), 2)
        for j, unit in enumerate(units):
            names = []
            for k, p in enumerate(unit):
                name = f"p{i}_{j}_{k}"
                P[name] = {}
                for a, b in p.items():
                    if a in "#@" or (a in (FILED, P60) and not NEW):
                        continue
                    P[name][a] = {y: b for y in years if only is None or a not in (FILED, P60) or y == only[len(people)]}
                names.append(name)
                people.append(p)
            B[f"b{i}_{j}"] = {"members": names}
            everyone += names
        H[f"h{i}"] = {"members": everyone, "region": {y: region for y in years}}
    return {"people": P, "benunits": B, "households": H}, people


cent = lambda x: int(round(float(x) * 100))


def law(y, p, c, i, threshold):
    """(year's repayment in pence, files) by SI 2009/470 and HMRC's criteria."""
    inp, got = lambda n: cent(p.get(n, 0)), lambda n: cent(c[n][i])
    plan = p.get("student_loan_plan")
    if plan is None:
        return 0, False
    t = {"PLAN_1": T1, "PLAN_2": T2, "PLAN_4": T4, "PLAN_5": dict.fromkeys(range(2015, 2027), 25000), "POSTGRADUATE": dict.fromkeys(range(2015, 2027), 21000)}[plan].get(y)
    t = cent(threshold(plan) if t is None else t)
    rate = 6 if plan == "POSTGRADUATE" else 9
    wage = inp(e) if y < 2029 else got(e)
    stat = sum(inp(n) for n in ("statutory_sick_pay", "statutory_maternity_pay", "statutory_paternity_pay"))
    class_1 = wage + stat + (max(0, inp("pension_contributions_via_salary_sacrifice") - 200000) if y >= 2029 else 0)
    payroll = 12 * 100 * (rate * max(0, class_1 - t) // 120000)
    if p.get(CH) == "CHAPTER_10":
        payroll = 0
    if p.get(P60, -1) >= 0:
        payroll = inp(P60)
    s = inp("self_employment_income")
    profit = 0 if s <= 100 * allowance(y) else max(0, s - inp("capital_allowances"))
    lost = got("trade_loss_relief_against_general_income")
    # who files
    share = {2017: 0.75, 2018: 0.5, 2019: 0.25}.get(y, 1 if y < 2017 else 0)
    room = max(0, inp("sublet_income") - 100 * lodger_limit(y) // p.get("@", 1))
    let = inp(rent) + room - int(round(share * inp("property_finance_costs"))) if inp(rent) > 0 else inp(rent) + room
    untaxed = inp(tips) + max(let, 0) if inp(tips) > 0 else 0
    takings = max(s, inp("self_employment_gross_receipts"))
    files = any((
        bool(p.get(FILED)), takings > 100 * allowance(y), profit > 0, lost > 0, let > 250000, room > 0, inp("property_rental_income") > 1000000, untaxed >= 250000,
        inp(sav) + inp("other_investment_income") + inp(div) >= 1000000, inp("capital_gains") > 100 * EXEMPT.get(y, 3000), y <= 2023 and got("CB_HITC") > 0,
        cap(y) is not None and got("total_income") + inp("employment_expenses") > 100 * cap(y), y <= 2027 and inp("employment_expenses") > 250000,
        got("pension_annual_allowance_chargeable_amount") > 0, p.get(CH) in ("CHAPTER_8", "CHAPTER_10"),
        y == 2015 and got("taxable_employment_income") + inp("private_pension_income") <= 0 and got("state_pension") > got("personal_allowance"),
    ))
    car = inp("company_car_benefit")
    job = max(0, wage + stat + car - inp("payroll_giving") - inp("employment_expenses"))
    U = sum(got(n) for n in UN) + inp("jsa_contrib_reported")
    benefits = sum(got(n) for n in ("state_pension", "carers_allowance", "carer_support_payment", "scottish_carer_supplement", "widowed_parents_allowance"))
    own, work = inp("personal_pension_contributions"), inp("employee_pension_contributions")
    earned = job + profit
    relief = min(own + work, max(earned, min(360000, earned + own))) if p["age"] < 75 else 0
    total = max(0, job - min(job, car) + profit + inp("private_pension_income") + benefits + (U if U > 200000 else 0) - lost - relief)
    due = max(payroll, rate * max(0, total - t) / 100) if files else payroll
    if plan == "PLAN_5" and y < 2026:
        due = 0
    b = inp("student_loan_balance")
    return (min(due, b) if b > 0 else due), files


def before(get, y, plans, p):
    """The formula of db1d9e68."""
    donation = get("payroll_giving")
    bik = np.minimum(get("taxable_employment_income") + donation, get("benefits_in_kind"))
    names = (*UN, "jsa_contrib")
    un, pence = sum(get(n) for n in names), sum(whole_pence(get(n)) for n in names)
    left = np.where(pence > 200000, 0, un) + get("incapacity_benefit") + get("esa_contrib_reported")
    income = np.maximum(get("net_income") + donation - bik - left, 0)
    t = np.array([float(getattr(p.thresholds, q.lower())) if q else np.inf for q in plans])
    due = get("student_loan_repayment_rate") * np.maximum(0, income - t)
    due = np.where([q != "PLAN_5" or y >= 2026 for q in plans], due, 0)
    b = np.maximum(0, get("student_loan_balance"))
    return np.where(b > 0, np.minimum(due, b), due)


def read(sim, y, people):
    get = lambda n: np.asarray(sim.calculate(n, y), float)
    leaf = sim.tax_benefit_system.parameters(f"{y}-04-30").gov.hmrc.student_loans
    plans = [p.get("student_loan_plan") for p in people]
    if not NEW:
        return get("student_loan_repayment") * 100
    c = {n: get(n) for n in NAMES}
    L = [law(y, p, c, i, lambda q: float(getattr(leaf.thresholds, q.lower()))) for i, p in enumerate(people)]
    return c, before(get, y, plans, leaf) * 100, np.array([l[0] for l in L], float), np.array([l[1] for l in L]), np.array([bool(q) for q in plans])


check = lambda old: f"{len(old)} {old.sum() / 100:.1f} {(np.arange(len(old)) % 97 * old).sum() / 100:.0f}"


def report(tag, c, old, due, files, borrower, people):
    new, filed = c["student_loan_repayment"] * 100, c["student_loan_repaid_through_tax_return"] > 0
    off_new, off_old = abs(new - due), abs(old - due)
    bad, worse, who = off_new > 1.1, off_new > off_old + 1.1, borrower & (files != filed)
    out = [f"@{tag} old-check {check(old)} borrowers {borrower.sum()} files {(files & borrower).sum()} old-wrong {(off_old > 1.1).sum()} new-wrong {bad.sum()} further {worse.sum()} who-differs {who.sum()} up {(new > old + 1.1).sum()} down {(new < old - 1.1).sum()}"]
    for i in np.flatnonzero(bad | worse | who)[:5]:
        out.append(f"@{tag} BAD new {new[i] / 100:.2f} old {old[i] / 100:.2f} law {due[i] / 100:.2f} files {files[i]} model {filed[i]} {people[i]}")
    return out


@pytest.mark.parametrize("y", range(2015, 2031))
def test_draw(y):
    out = []
    for tag, homes in (("D", draw(y, 110, 553000)), ("L", limits(y))):
        S, people = situation(homes, [y])
        got = read(Simulation(situation=S), y, people)
        if not NEW:
            out.append(f"@{tag}{y} old-check {check(got)}")
            continue
        out += report(f"{tag}{y}", *got, people)
        if tag == "L":
            filed, due = got[0]["student_loan_repaid_through_tax_return"] > 0, got[0]["student_loan_repayment"]
            wrong = [(p["#"], due[i]) for i, p in enumerate(people) if "#" in p and filed[i] != bool(p["#"][2])]
            out.append(f"@L{y} sides wrong {len(wrong)} {wrong[:6]}")
    pytest.fail("\n".join(out), pytrace=False)


@pytest.mark.parametrize("seed", range(4))
def test_years(seed):
    """Six years in one simulation. Each person's entries are for one of them only."""
    if not NEW:
        pytest.skip()
    r, years = random.Random(5100 + seed), [2022, 2023, 2024, 2025, 2026, 2027]
    homes = [(REGIONS[k % 5], u) for k, (_, u) in enumerate(draw(2024, 40, 730000 + 17 * seed))]
    if seed == 3:  # each person alone in a simulation
        homes = [(REGIONS[k % 5], [[p]]) for k, p in enumerate([p for _, u in homes for v in u for p in v if FILED in p or P60 in p][:14])]
    out, total = [], dict(n=0, bad=0)
    groups = [homes] if seed < 3 else [[h] for h in homes]
    for group in groups:
        number = sum(len(u) for _, v in group for u in v)
        only = [r.choice(years) for _ in range(number)]
        S, people = situation(group, years, only)
        sim = Simulation(situation=S)
        if seed == 1:
            sim = sim.clone()
        if seed == 2:
            sim = sim.get_branch("other")
        for y in r.sample(years, 6):
            seen = [{a: b for a, b in p.items() if a not in (FILED, P60) or only[i] == y} for i, p in enumerate(people)]
            lines = report(f"Y{seed}-{y}", *read(sim, y, seen), seen)
            total["n"] += len(seen)
            total["bad"] += len(lines) - 1
            out += lines if seed < 3 else lines[1:]
    pytest.fail("\n".join([f"@Y{seed} person-years {total}", *out[:30]]), pytrace=False)


pp, ec, er_, pen, exp, se = "personal_pension_contributions", "employee_pension_contributions", "employer_pension_contributions", "private_pension_income", "employment_expenses", "self_employment_income"
ROWS = [
    (2025, 1, {e: 26000, pen: 60000}, 5394.15, 0), (2025, 2, {se: 35000, pp: 4000}, 587.70, 227.70), (2025, 1, {se: 100000, pp: 60000}, 6654.15, 1254.15), (2025, 1, {e: 40000, sav: 9000}, 2064.15, 1248), (2027, 1, {e: 30000}, 179.55, 168), (2027, 6, {e: 21120}, 7.20, 0),
    (2026, 5, {e: 20000, se: 20000, pp: 4000}, 1350, 990), (2026, 5, {e: 30000, exp: 3000}, 180, 444), (2029, 2, {e: 30000, "pension_contributions_via_salary_sacrifice": 6000}, 51.03, 408), (2025, 2, {e: 60000, se: 1500, pp: 20000}, 2972.70, 2832), (2025, 2, {e: 60000, pp: 20000}, 2837.70, 2832),
    (2025, 2, {e: 40000, se: 1500, ec: 4000}, 1172.70, 1032), (2025, 2, {e: 40000, "trading_loss": 10000}, 137.70, 1032), (2025, 2, {e: 20000, rent: 60000}, 4637.70, 4637.70), (2025, 2, {se: 43470}, 1350, 1350), (2026, 5, {e: 40000, rent: 2500}, 1575, 1344), (2026, 5, {e: 40000, rent: 2501}, 1575.09, 1575.09),
    (2026, 5, {e: 40000, rent: 2400, tips: 2400}, 1782, 1782), (2026, 5, {e: 40000, rent: 1250, tips: 1249}, 1574.91, 1344), (2026, 5, {e: 40000, rent: 1250, tips: 1250}, 1575, 1575), (2026, 5, {e: 40000, sav: 9999}, 2249.91, 1344), (2026, 5, {e: 40000, sav: 10000}, 2250, 2250),
    (2025, 1, {e: 40000, exp: 3000, pen: 20000}, 2784.15, 2784.15), (2026, 5, {e: 40000, sav: 6000, exp: 2500}, 1665, 1344), (2026, 5, {e: 40000, sav: 6000, exp: 2501}, 1664.91, 1664.91), (2025, 1, {e: 80000, sav: 5000, er_: 60000}, 5304.15, 4848), (2025, 1, {e: 80000, sav: 5000, er_: 65000}, 5304.15, 5304.15),
    (2025, 1, {e: 40000, pen: 20000, "self_employment_gross_receipts": 6000}, 3054.15, 3054.15), (2025, 1, {e: 40000, sav: 5000, CH: "CHAPTER_10"}, 1704.15, 1704.15), (2025, 2, {e: 60000, pp: 20000, CH: "CHAPTER_10", P60: 2376}, 2837.70, 2376), (2025, 2, {e: 40000, "trading_loss": 10000, P60: 0}, 137.70, 137.70),
    (2025, 2, {e: 20000, pen: 30000, FILED: True}, 1937.70, 1937.70), (2025, 2, {e: 20000, pen: 30000}, 1937.70, 0), (2025, 2, {e: 60000, pp: 20000, CH: "CHAPTER_10"}, 2837.70, 1037.70), (2025, 2, {e: 33000}, 407.70, 396), (2025, 2, {e: 33000, P60: 446}, 407.70, 446), (2025, 2, {e: 40000, exp: 2000}, 857.70, 1032), (2025, 2, {e: 40000, exp: 2000, P60: 0}, 857.70, 0),
    (2026, 5, {se: 30000, "jsa_contrib_reported": -500}, 546.09, 450), (2026, 5, {se: 30000, "jsa_contrib_reported": -500, div: 2100}, 546.09, 639), (2026, 2, {e: 60000}, 2755.35, 2748),
]


def test_rows():
    out = [f"@R rows {len(ROWS)}"]
    for y, plan, inputs, was, now in ROWS:
        q = {1: "PLAN_1", 2: "PLAN_2", 5: "PLAN_5", 6: "POSTGRADUATE"}[plan]
        S, people = situation([("LONDON", [[{"age": 38, "student_loan_plan": q, **inputs}]])], [y])
        got = float(Simulation(situation=S).calculate("student_loan_repayment", y)[0])
        want = now if NEW else was
        if abs(got - want) > 0.006:
            out.append(f"@R {y} {q} {inputs} got {got:.2f} description {want}")
    S, _ = situation([("LONDON", [[{"age": 38, "student_loan_plan": "PLAN_1", e: 55000, div: 5000}, {"age": 5}]])], [2023])
    out.append(f"@R child {Simulation(situation=S).calculate('student_loan_repayment', 2023)[0]:.2f}")
    pytest.fail("\n".join(out), pytrace=False)


def test_paths():
    """Entries through reforms, marginal rates, later entries and exports."""
    if not NEW:
        pytest.skip()
    from policyengine_uk.data import UKSingleYearDataset
    out = []
    base = {"age": {2025: 38, 2026: 39}, "student_loan_plan": {2025: "PLAN_2", 2026: "PLAN_2"}, e: {2025: 40000, 2026: 40000}, pen: {2025: 30000, 2026: 30000}}
    def one(**kw):
        extra = kw.pop("extra", {})
        return Simulation(situation={"people": {"a": {**base, **extra}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"], "region": {2025: "LONDON", 2026: "LONDON"}}}}, **kw)
    show = lambda s: [round(float(s.calculate("student_loan_repayment", y)[0]), 2) for y in (2025, 2026)]
    tries = {"none": {}, "files 2025": {FILED: {2025: True}}, "p60 2025": {P60: {2025: 700}}}
    for label, extra in tries.items():
        s = one(extra=extra)
        out.append(f"@P {label}: {show(s)} mtr {[round(float(s.calculate('marginal_tax_rate', y)[0]), 4) for y in (2025, 2026)]} after {show(s)}")
        r = one(extra=extra, reform={"gov.hmrc.student_loans.thresholds.plan_2": {"2025-01-01.2030-12-31": 30000}})
        out.append(f"@P {label} reform: {show(r)} baseline {show(r.baseline) if getattr(r, 'baseline', None) is not None else None}")
        late = one()
        show(late)
        for name, value in extra.items():
            late.set_input(name, 2025, np.array([value[2025]]))
        for name in ("student_loan_repayment", "student_loan_repaid_through_tax_return"):
            late.delete_arrays(name)
        out.append(f"@P {label} set later: {show(late)} clone {show(late.clone())}")
        try:
            frame = s.to_input_dataframe()
            out.append(f"@P {label} frame: {[c for c in frame.columns if 'files_tax' in c or 'payroll_ded' in c]}")
        except Exception as error:
            out.append(f"@P {label} frame error {type(error).__name__} {str(error)[:150]}")
        try:
            import pandas as pd
            row = {"person_id": [1], "person_benunit_id": [1], "person_household_id": [1], "age": [38], "student_loan_plan": ["PLAN_2"], e: [40000.0], pen: [30000.0], **{a: [b[2025]] for a, b in extra.items()}}
            home = {"household_id": [1], "household_weight": [1.0], "region": ["LONDON"], "tenure_type": ["OWNED_OUTRIGHT"], "rent": [0.0], "council_tax": [0.0]}
            s = Simulation(dataset=UKSingleYearDataset(person=pd.DataFrame(row), benunit=pd.DataFrame({"benunit_id": [1]}), household=pd.DataFrame(home), fiscal_year=2025))
            out.append(f"@P {label} dataset: {show(s)}")
            for y in (2025, 2026):
                d = UKSingleYearDataset.from_simulation(s, fiscal_year=y)
                again = Simulation(dataset=d)
                out.append(f"@P {label} export {y}: {[round(float(again.calculate('student_loan_repayment', z)[0]), 2) for z in range(y, 2028)]} {[c for c in d.person.columns if c in (FILED, P60)]}")
        except Exception as error:
            out.append(f"@P {label} export error {type(error).__name__} {str(error)[:150]}")
    pytest.fail("\n".join(out), pytrace=False)
