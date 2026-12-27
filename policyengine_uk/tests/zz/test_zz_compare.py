"""Throwaway: what moves between the parent commit and the repair, for made-up households."""
import collections, json, math, random
from pathlib import Path
import numpy as np, pytest
from policyengine_core.periods import period
from policyengine_uk.utils.student_loans import student_loan_income as new_income
from policyengine_uk import Simulation
from policyengine_uk.utils import student_loan_interest
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.student_loans import BENEFITS_NEVER_COUNTED, UNEARNED_INCOME

HERE = Path(__file__).parent
PLANS = ["PLAN_1", "PLAN_2", "PLAN_4", "PLAN_5", "POSTGRADUATE"]
KEYS = dict(PLAN_1="plan_1", PLAN_2="plan_2", PLAN_4="plan_4", PLAN_5="plan_5", POSTGRADUATE="postgraduate")
max_, min_, where = np.maximum, np.minimum, np.where


OLD = {}
exec((HERE / "old_student_loans.txt").read_text(), OLD)
old_income = OLD["student_loan_income"]


def own(seed, count, both=False):
    r = random.Random(seed); homes = []
    m = lambda a, b: round(r.uniform(a, b), 2)
    def adult(lo, hi, loan=0.75):
        p = {"age": r.randint(lo, hi)}
        old = p["age"] >= 66
        if r.random() < (0.25 if old else 0.8): p["employment_income"] = r.choice([m(3000, 30000), m(20000, 60000), m(50000, 180000), 30000, 40000])
        if r.random() < 0.3: p["self_employment_income"] = r.choice([m(1, 1500), 1000, m(1000, 30000), m(20000, 90000)])
        elif r.random() < 0.08: p["trading_loss"] = m(100, 20000)
        if r.random() < 0.06: p["loss_relief"] = m(100, 20000)
        if old or r.random() < 0.08: p["private_pension_income"] = m(500, 45000)
        if old and r.random() < .8: p["state_pension_reported"] = m(3000, 11000)
        for n, q in dict(savings_interest_income=.25, dividend_income=.2, property_income=.2, miscellaneous_income=.08).items():
            if r.random() < q: p[n] = r.choice([m(1, 2500), 2000, 2000.01, m(2000, 30000)])
        N = r.random
        if N() < .22: p["property_income"] = r.choice([2500, 2500.01, 2501, m(2000, 3000), m(0, 60000), m(2500, 20000)])
        if "property_income" in p and N() < .35: p["property_rental_income"] = round(p["property_income"] + r.choice([m(0, 3000), m(3000, 12000)]), 2) if N() < .7 else max(p["property_income"], r.choice([10000, 10000.01, 10001]))
        if "property_income" in p and N() < .2: p["property_finance_costs"] = m(100, 6000)
        if N() < .07: p[r.choice(["sublet_income", "rent_from_boarders_and_lodgers"])] = r.choice([m(1000, 12000), 7500, 7500.01, 4250, 4251, m(7500, 11000)])
        if N() < .15: p["savings_interest_income"] = r.choice([9999, 9999.99, 10000, 5000, m(8000, 12000), m(0, 60000)])
        if N() < .15: p["dividend_income"] = r.choice([9999, 9999.99, 10000, 5000, m(8000, 12000), m(0, 60000)])
        if N() < .06: p["other_investment_income"] = m(100, 8000)
        if N() < .07: p["miscellaneous_income"] = r.choice([2499.99, 2500, m(1500, 3500), m(0, 20000)])
        if N() < .12: p["property_income"], p["miscellaneous_income"] = r.choice([(1250, 1249), (1250, 1249.99), (1250, 1250), (m(100, 2500), m(100, 2499)), (m(100, 2500), m(100, 2499)), (-m(100, 900), m(2300, 2700)), (2500, m(.01, 5))])
        if N() < .08: p["capital_gains"] = r.choice([3000, 3001, 12300, 12301, m(0, 20000), m(10000, 80000)])
        if N() < .12: p["employment_income"] = r.choice([99999, 100000, 100001, m(85000, 105000), m(130000, 155000), 150000, 150001])
        if N() < .12: p["private_pension_income"] = r.choice([m(500, 45000), m(40000, 160000), 10000])
        if N() < .12: p["files_tax_return"] = N() < .7
        for n, q in dict(personal_pension_contributions=.25, employee_pension_contributions=.25, pension_contributions_via_salary_sacrifice=.15).items():
            if r.random() < q: p[n] = m(100, 12000)
        if both:
            p.pop("self_employment_income", None); p.pop("trading_loss", None)
            p["employment_income"] = r.choice([m(24000, 45000), m(28000, 70000), 37000, 40000, 60000])
            if r.random() < .75: p["self_employment_income"] = r.choice([m(1001, 6000), 1500, m(1000, 25000)])
            else: p["trading_loss"] = m(100, 20000)
            if r.random() < .6: p[r.choice(["personal_pension_contributions", "employee_pension_contributions"])] = r.choice([m(100, 25000), 1500, 4000])
        if r.random() < .06: p["payroll_giving"] = m(50, 1500)
        pay = p.get("employment_income", 0)
        if pay < p.get("pension_contributions_via_salary_sacrifice", 0): del p["pension_contributions_via_salary_sacrifice"]
        if pay > 12000 and N() < .16: p["employment_expenses"] = r.choice([m(50, 2500), 2500, 2500.01, 2501, m(2500, 3500), m(2500, 9000), round(pay * r.uniform(.05, .3), 2)])
        if N() < .12: p["employer_pension_contributions"] = r.choice([m(500, 20000), m(20000, 110000), 40000, 40000.5, 60000, 60001])
        p["unused_pension_annual_allowance"] = r.choice([0, 0, 0, m(0, 40000)])
        s0 = p.get("self_employment_income", 0)
        if s0 and N() < .3: p["self_employment_gross_receipts"] = round(s0 + r.choice([m(0, 900), m(500, 30000)]), 2)
        elif N() < .08: p["self_employment_gross_receipts"] = r.choice([999.99, 1000, 1000.01, 1001, 3000, 3001, m(1, 5000), m(1000, 40000)])
        if s0 and N() < .08: p["capital_allowances"] = r.choice([s0, m(50, 6000)])
        if N() < .06: p["owned_company_intermediary_earnings_chapter"] = r.choice(["CHAPTER_8", "CHAPTER_9", "CHAPTER_10"])
        if old and N() < .3: p["state_pension_reported"] = r.choice([m(10000, 14500), 10600, 10601])
        if r.random() < .05: p["statutory_sick_pay"] = m(100, 3000)
        if r.random() < .04: p["esa_contrib_reported"] = m(100, 5000)
        if r.random() < .06: p["jsa_contrib_reported"] = m(100, 3000)
        if r.random() < .03: p["incapacity_benefit"] = m(100, 3000)
        if r.random() < .05: p["company_car_benefit"] = m(500, 9000)
        if r.random() < .05: p["gift_aid"] = m(10, 3000)
        if N() < .1: p["student_loan_payroll_deductions"] = r.choice([0, 0, m(1, 600), round(pay * r.uniform(0, .07), 2)])
        if r.random() < loan:
            p["student_loan_plan"] = r.choice(PLANS)
            if r.random() < .2: p["student_loan_balance"] = m(10, 30000)
        return p
    for i in range(count):
        kind = r.choice(["single", "couple", "pensioners", "grown child", "two families", "lone parent"])
        kids = [{"age": r.randint(0, 15)} for _ in range(r.randint(1, 3))]
        u = {"single": lambda: [[adult(20, 64)]], "couple": lambda: [[adult(22, 64), adult(22, 64)] + (kids if r.random() < .5 else [])],
             "pensioners": lambda: [[adult(66, 85), adult(60, 85)]], "grown child": lambda: [[adult(42, 64), adult(42, 64)], [adult(19, 28)]],
             "two families": lambda: [[adult(22, 50), adult(22, 50)] + kids, [adult(22, 60)]], "lone parent": lambda: [[adult(22, 50)] + kids]}[kind]()
        region = r.choice(["SCOTLAND", "WALES", "NORTHERN_IRELAND", "LONDON", "NORTH_EAST", "SOUTH_WEST"])
        homes.append({"id": f"o{i}", "kind": kind, "units": [{"people": x, "inputs": {}} for x in u],
                      "inputs": {"region": region, "tenure_type": r.choice(["RENT_PRIVATELY", "OWNED_OUTRIGHT"]), "savings": r.choice([0, 5000, 20000]), "rent": 0}})
    return homes


def situation(homes, y):
    P, B, H, people = {}, {}, {}, []
    for h in homes:
        allp = []
        for j, u in enumerate(h["units"]):
            ms = []
            for i, p in enumerate(u["people"]):
                n = f"p{h['id']}_{j}_{i}"; P[n] = {k: {str(y): v} for k, v in p.items()}; ms.append(n); people.append((h, p))
            B[f"b{h['id']}_{j}"] = {"members": ms, **{k: {str(y): v} for k, v in u["inputs"].items()}}; allp += ms
        H[f"h{h['id']}"] = {"members": allp, **{k: {str(y): v} for k, v in h["inputs"].items()}}
    return {"people": P, "benunits": B, "households": H}, people


LAST = []
AEA = {2015: 11100, 2016: 11100, 2017: 11300, 2018: 11700, 2019: 12000, 2020: 12300, 2021: 12300, 2022: 12300, 2023: 6000}
SHARE = {2017: 75, 2018: 50, 2019: 25}


def pension_charge(y, p, i, c, relief):
    """The annual allowance, typed again: s. 228 to 228C and 228ZA. Pence."""
    inp = lambda n: round(p.get(n, 0) * 100)
    young = p["age"] < 75
    member = (inp("personal_pension_contributions") + inp("employee_pension_contributions")) if young else 0
    sac = min(inp("pension_contributions_via_salary_sacrifice"), inp("employment_income"))
    given = member + inp("employer_pension_contributions") + sac
    spare = inp("unused_pension_annual_allowance")
    if y == 2015:
        first = given * 94 / 366; over = max(0, first - 8000000); left = min(4000000, max(0, 8000000 - first))
        used = min(over, spare)
        return over - used + max(0, given - first - left - (spare - used)) > 1
    income = round(float(c["net_income"][i]) * 100)
    full, start, low, floor_ = (4000000, 15000000, 11000000, 1000000) if y < 2020 else (4000000, 24000000, 20000000, 400000) if y < 2023 else (6000000, 26000000, 20000000, 1000000)
    adjusted = income + inp("employer_pension_contributions") + sac
    threshold = income - relief + sac
    allowance = max(floor_, full - max(0, adjusted - start) // 200 * 100) if threshold > low else full
    return given - allowance - spare > 1


def pension_relief(p, y, c, i):
    inp = lambda n: round(p.get(n, 0) * 100)
    wages = round(float(c["employment_income"][i]) * 100) + inp("statutory_sick_pay") - inp("payroll_giving") - inp("employment_expenses")
    gross = max(0, wages + inp("company_car_benefit"))
    profit = max(0, inp("self_employment_income") - inp("capital_allowances") - round(float(c["trading_allowance_deduction"][i]) * 100))
    limit = max(gross + profit, min(360000, gross + profit + inp("personal_pension_contributions")))
    return min(inp("personal_pension_contributions") + inp("employee_pension_contributions"), limit) if p["age"] < 75 else 0


def who_files(y, h, p, i, c):
    """Why HMRC wants a return, from the inputs, in whole pence. HMRC's figures are typed here again."""
    pc = lambda n: round(float(c[n][i]) * 100)
    inp = lambda n: round(p.get(n, 0) * 100)
    why = []
    if p.get("files_tax_return"): why.append("entered")
    if inp("self_employment_income") - inp("capital_allowances") - pc("trading_allowance_deduction") > 0 or pc("trade_loss_relief_against_general_income") > 0: why.append("trade")
    if max(inp("self_employment_income"), inp("self_employment_gross_receipts")) > (0 if y < 2017 else 100000 if y < 2027 else 300000):
        if "trade" not in why: why.append("receipts")
    if y < 2028 and inp("employment_expenses") > 250000: why.append("job expenses")
    if pension_charge(y, p, i, c, pension_relief(p, y, c, i)): why.append("annual allowance")
    if p.get("owned_company_intermediary_earnings_chapter") in ("CHAPTER_8", "CHAPTER_10"): why.append("off-payroll")
    if y == 2015 and pc("state_pension") > 1060000 and not any(p.get(n) for n in ("employment_income", "private_pension_income", "statutory_sick_pay", "company_car_benefit")): why.append("state pension")
    room = lambda q: round(q.get("sublet_income", 0) * 100) + round(q.get("rent_from_boarders_and_lodgers", 0) * 100)
    lets = sum(room(q) > 0 for u in h["units"] for q in u["people"])
    over = max(0, room(p) - (425000 if y == 2015 else 750000) // (2 if lets > 1 else 1))
    share = 100 if y < 2017 else SHARE.get(y, 0)
    if over > 0: why.append("lodger")
    if inp("property_income") + over - inp("property_finance_costs") * share / 100 > 250000: why.append("rent")
    if inp("property_rental_income") > 1000000: why.append("gross rent")
    if max(0, inp("savings_interest_income") + inp("other_investment_income")) + inp("dividend_income") >= 1000000: why.append("savings")
    if inp("miscellaneous_income") >= 250000: why.append("other")
    let = max(0, round(inp("property_income") + over - inp("property_finance_costs") * share / 100))
    if "rent" not in why and "other" not in why and inp("miscellaneous_income") > 0 and let + inp("miscellaneous_income") >= 250000: why.append("rent and other together")
    if inp("capital_gains") > AEA.get(y, 3000) * 100: why.append("gains")
    wages = pc("employment_income") + inp("statutory_sick_pay") - inp("payroll_giving") - inp("employment_expenses")
    wages += inp("employment_expenses")  # before tax reliefs (SAM100050)
    total = max(0, wages + inp("company_car_benefit")) + max(0, inp("self_employment_income") - inp("capital_allowances") - pc("trading_allowance_deduction")) - pc("net_pay_pension_relief")
    total += sum(pc(n) for n in ("taxable_pension_income", "taxable_social_security_income", "taxable_property_income", "taxable_savings_interest_income", "taxable_dividend_income", "taxable_miscellaneous_income"))
    if total > {2023: 15000000}.get(y, 10000000 if y < 2023 else math.inf): why.append("income")
    unit = next(u for u in h["units"] if any(q is p for q in u["people"]))["people"]
    if y <= 2023 and any(q["age"] < 16 for q in unit) and p["age"] >= 18:
        ani = pc("adjusted_net_income")
        first = i - next(k for k, q in enumerate(unit) if q is p)
        others = [round(float(c["adjusted_net_income"][first + k]) * 100) for k in range(len(unit)) if first + k != i]
        if ani >= 5010000 and ani >= max(others): why.append("child benefit")
    return why


def law(sim, y, p, i, c, T, files):
    """Worked out apart from the model's own formula, in exact pence, from the inputs where it can be."""
    plan = p.get("student_loan_plan")
    if not plan or y < {"PLAN_5": 2026, "PLAN_2": 2016, "POSTGRADUATE": 2019}.get(plan, 0):
        LAST[:] = [0, None, None]; return 0
    pc = lambda n: round(float(c[n][i]) * 100)
    inp = lambda n: round(p.get(n, 0) * 100)
    t, rate = round(T[KEYS[plan]] * 100), (6 if plan == "POSTGRADUATE" else 9)
    # gross profit: the trading allowance is £1,000 from 2017-18
    sac = max(0, inp("pension_contributions_via_salary_sacrifice") - 200000) if y >= 2029 else 0
    e = pc("employment_income") + inp("statutory_sick_pay") + sac
    payroll = 12 * (rate * max(0, e - t) // 120000)
    reg29 = None; total = e
    profit = max(0, inp("self_employment_income") - inp("capital_allowances") - pc("trading_allowance_deduction"))
    lossrel = pc("trade_loss_relief_against_general_income")
    if files:
        jsa = pc("jsa_contrib"); un = max(0, jsa) + pc("taxable_property_income") + pc("taxable_savings_interest_income") + pc("taxable_dividend_income") + pc("taxable_miscellaneous_income")
        wages = pc("employment_income") + inp("statutory_sick_pay") - inp("payroll_giving") - inp("employment_expenses")
        gross = max(0, wages + inp("company_car_benefit")); w = gross - min(gross, inp("company_car_benefit"))
        earn = w + max(0, profit - inp("loss_relief")) + pc("taxable_pension_income") + pc("taxable_social_security_income") - pc("esa_contrib_reported") - pc("incapacity_benefit") - jsa
        rel = pension_relief(p, y, c, i)
        total = earn + (un if un > 200000 else 0) - lossrel - rel
        reg29 = rate * max(0, total - t) / 10000
    # A return adds the difference where its figure is more, and pays nothing back.
    # A deemed employer (Chapter 10) deducts nothing, so nothing stands (ESM10019).
    if files and p.get("owned_company_intermediary_earnings_chapter") == "CHAPTER_10": payroll = 0
    if "student_loan_payroll_deductions" in p: payroll = inp("student_loan_payroll_deductions") / 100
    due = payroll if reg29 is None or payroll > reg29 else reg29
    b = p.get("student_loan_balance", 0)
    LAST[:] = [payroll, reg29, max(0, total) / 100]
    return min(due, b) if b > 0 else due


PAYS = (0, 12000, 24000, 26500, 30000, 40000, 55000, 80000, 97500, 104000, 125000, 150000)
WIDE = (0, 500, 1500, 2000, 2000.01, 2300, 2500, 2501, 3500, 5000, 7500, 9999, 10000, 12500, 20000, 35000, 60000, 100000)


def sweep(part):
    """Each amount over its full range, with pay over its own, and other income beside it that only a return counts. One person a home."""
    beside = {"savings_interest_income": 6000}, {"private_pension_income": 20000}
    sources = dict(property_income=((2500.01,), [{}]), savings_interest_income=((9999.99, 10001), [{}]), dividend_income=((9999.99, 10001), [{}]), miscellaneous_income=((2499.99,), [{}]),
                   private_pension_income=((12570, 50270), [{}])) if part == 1 else dict(
                   self_employment_income=((1000, 1000.01, 3000, 3001), beside), self_employment_gross_receipts=((1000, 1000.01, 3000, 3001), beside[:1]),
                   employment_expenses=((2500.01, 3000), beside), employer_pension_contributions=((40000, 40001, 60001, 80000), beside[:1]), capital_gains=((3000, 3001, 12301), beside[1:]),
                   sublet_income=((7501,), beside[:1]), property_rental_income=((10001,), [{"property_income": 0, "savings_interest_income": 6000}]))
    homes = []; k = 0
    for pay in PAYS:
        for name, (limits, others) in sources.items():
            for other in others:
                for amount in sorted({*WIDE, *limits}):
                    if name == "employment_expenses" and amount > pay * .7: continue
                    p = {"age": 70 if name == "private_pension_income" and k % 2 else 40, "unused_pension_annual_allowance": 0, **other, name: amount, "student_loan_plan": PLANS[k % 5]}; k += 1
                    if pay: p["employment_income"] = pay
                    homes.append({"id": f"s{k}", "kind": "single", "units": [{"people": [p], "inputs": {}}], "inputs": {"region": ("SCOTLAND", "WALES", "NORTHERN_IRELAND", "LONDON")[k % 4]}})
    return homes


PAIRS = ((1250, 1249), (1250, 1249.99), (1250, 1250), (2400, 2400), (1500, 1500), (2500, 2499), (2499.99, .01), (2500, .01), (-500, 2499), (-500, 2500), (500, 1999), (500, 2000), (1, 2499))


def together():
    """Rent beside other untaxed income, under and over £2,500 together."""
    homes = []; k = 0
    for pay in PAYS:
        for rent, tips in PAIRS:
            for more in ({}, {"savings_interest_income": 6000}):
                p = {"age": 40, "unused_pension_annual_allowance": 0, "property_income": rent, "miscellaneous_income": tips, **more, "student_loan_plan": PLANS[k % 5]}; k += 1
                if pay: p["employment_income"] = pay
                homes.append({"id": f"t{k}", "kind": "single", "units": [{"people": [p], "inputs": {}}], "inputs": {"region": ("SCOTLAND", "WALES", "NORTHERN_IRELAND", "LONDON")[k % 4]}})
    return homes


FACTS = "files_tax_return", "student_loan_payroll_deductions"


def nothing_entered(homes, y):
    """The repayment of the people in homes with an entry, by their place, when nobody enters it."""
    has = [h for h in homes if any(n in p for u in h["units"] for p in u["people"] for n in FACTS)]
    if not has: return {}
    blank = [{**h, "units": [{**u, "people": [{k: v for k, v in p.items() if k not in FACTS} for p in u["people"]]} for u in h["units"]]} for h in has]
    got = np.asarray(Simulation(situation=situation(blank, y)[0]).calculate("student_loan_repayment", y), float)
    return {id(p): g for p, g in zip([p for h in has for u in h["units"] for p in u["people"]], got)}


SETS = {"together": together, "own-a": lambda: own(261227, 330), "own-b": lambda: own(550912, 330), "own-both": lambda: own(48213, 120, True), "sweep-1": lambda: sweep(1), "sweep-2": lambda: sweep(2),
        "second": lambda: json.loads((HERE / "income-second-income.json").read_text()), "pensions": lambda: json.loads((HERE / "income-pensions.json").read_text())}
YEARS = list(range(2015, 2031))
NAMES = "employment_income trading_allowance_deduction trade_loss_relief_against_general_income taxable_property_income taxable_savings_interest_income taxable_dividend_income taxable_miscellaneous_income taxable_pension_income taxable_social_security_income esa_contrib_reported state_pension pension_contributions_relief ni_class_1_income net_income student_loan_repaid_through_tax_return jsa_contrib incapacity_benefit benefits_in_kind employment_benefits adjusted_net_income net_pay_pension_relief".split()


def everyone():
    homes = []
    for n in SETS:
        for h in SETS[n](): homes.append({**h, "id": n.replace("-", "") + str(h["id"])})
    return homes


@pytest.mark.parametrize("part", range(16))
def test_compare(part, name="own-a"):
    homes = everyone(); kinds = {}; other = collections.Counter(); bad = []; tot = collections.Counter(); hk = collections.Counter(); peak = {}
    for y in YEARS[part::16]:
        S, people = situation(homes, y)
        new = Simulation(situation=S); old = Simulation(situation=S, reform={"gov.hmrc.student_loans.thresholds.plan_4": {"2015-01-01.2021-04-05": 25_000}} if y < 2021 else None)
        import copy
        a = np.asarray(new.calculate("student_loan_repayment", y), float)
        assert new.tax_benefit_system.variables is not old.tax_benefit_system.variables
        var = copy.copy(old.tax_benefit_system.variables["student_loan_repayment"]); var.formulas = copy.copy(var.formulas)
        ns = {"__name__": "old"}; exec((HERE / "old_student_loan_repayment.txt").read_text(), ns); ns["student_loan_income"] = old_income
        for k in list(var.formulas): var.formulas[k] = ns["student_loan_repayment"].__dict__["formula"]
        old.tax_benefit_system.variables["student_loan_repayment"] = var
        for n in ("carers_allowance", "carer_support_payment"):
            ns = {}; exec((HERE / f"old_{n}.txt").read_text(), ns)
            w = copy.copy(old.tax_benefit_system.variables[n]); w.formulas = copy.copy(w.formulas)
            for k in list(w.formulas): w.formulas[k] = ns[n].__dict__["formula"]
            old.tax_benefit_system.variables[n] = w
        b = np.asarray(old.calculate("student_loan_repayment", y), float)
        keep = student_loan_interest.student_loan_income
        student_loan_interest.student_loan_income = old_income
        ib = np.asarray(old.calculate("plan_2_interest_rate", y), float)
        student_loan_interest.student_loan_income = keep
        ia = np.asarray(new.calculate("plan_2_interest_rate", y), float)
        c = {n: np.asarray(new.calculate(n, y), float) for n in NAMES}
        basis = np.asarray(new_income(new.populations["person"], period(str(y)), new.tax_benefit_system.parameters), float)
        T = {k: float(new.tax_benefit_system.parameters.gov.hmrc.student_loans.thresholds.children[k](f"{y}-04-30")) for k in KEYS.values()}
        tot["people"] += len(people)
        empty = nothing_entered(homes, y)
        for i, (h, p) in enumerate(people):
            if "student_loan_plan" not in p: assert a[i] == b[i] == 0; continue
            tot["borrower-years"] += 1
            reasons = who_files(y, h, p, i, c)
            files = bool(c["student_loan_repaid_through_tax_return"][i])
            if bool(reasons) != files: tot["FILES DIFFER"] += 1; bad.append((y, reasons, files, p))
            law(new, y, p, i, c, T, True); alt = max(x or 0 for x in LAST[:2])
            l = law(new, y, p, i, c, T, bool(reasons))
            for x in reasons: tot["by " + x] += 1; tot["only by " + x] += len(reasons) == 1
            if abs(a[i] - l) > 0.03: bad.append((y, round(a[i], 2), round(l, 2), round(b[i], 2), p))
            if abs(b[i] - l) > 0.03: tot["old wrong"] += 1
            e = empty.get(id(p), a[i]); drawn = h["id"].startswith("own")
            for z in ("all", "drawn")[: 1 + drawn]:
                tot[f"none entered {z}"] += 1
                if abs(e - l) <= .03 < abs(b[i] - l): tot[f"none entered {z} comes right"] += 1
                if abs(e - l) <= .03 and abs(b[i] - l) > 12.03: tot[f"none entered {z} comes right by over 12"] += 1
                if abs(b[i] - l) + 12.03 < abs(e - l): tot[f"none entered {z} over 12 further"] += 1
                if abs(b[i] - l) <= .03 < abs(e - l): tot[f"none entered {z} was right"] += 1
                if abs(b[i] - l) + .03 < abs(e - l):
                    tot[f"none entered {z} further"] += 1
                    tot[f"none entered {z} further " + ("+".join(n[:5] for n in FACTS if n in p and p[n] is not False) or "no entry")] += 1
                    peak["u none"] = max(peak.get("u none", 0), round(abs(e - l) - abs(b[i] - l), 2))
            if "rent and other together" in reasons and len(reasons) == 1: tot["together moves"] += abs(a[i] - b[i]) >= .005
            if abs(b[i] - l) + 0.03 < abs(a[i] - l): tot["FURTHER"] += 1; bad.append(("FURTHER", y, round(a[i], 2), round(l, 2), round(b[i], 2), p))
            if not reasons:
                cap = p.get("student_loan_balance", 0); alt = min(alt, cap) if cap > 0 else alt
                tot["not filing"] += 1
                if alt > l + 12:
                    un = sum(c[n][i] for n in NAMES[3:7]) + max(0, c["jsa_contrib"][i])
                    kind = "+".join(k for k, t in (("pension or benefit", c["taxable_pension_income"][i] + c["taxable_social_security_income"][i] > 0), ("unearned over 2000", un > 2000)) if t) or "other"
                    if "student_loan_payroll_deductions" in p: kind = "p60 entered"
                    if y >= 2024 and any(q["age"] < 16 for u in h["units"] for q in u["people"]) and c["adjusted_net_income"][i] > 60100: tot["unseen: child benefit charge from 2024"] += 1
                    tot["unseen: " + kind] += 1; peak["u " + kind] = max(peak.get("u " + kind, 0), round(alt - l, 2))
            d = a[i] - b[i]
            pay, ret, interest_income = LAST
            if p["student_loan_plan"] == "PLAN_2" and y >= 2016 and abs(basis[i] - interest_income) > .03: tot["INTEREST INCOME NOT LAW"] += 1; bad.append(("INTEREST", y, float(basis[i]), interest_income, p))
            stands = ret is not None and pay > ret
            if ret is not None: tot["filers"] += 1; tot["filers with pay"] += p.get("employment_income", 0) > 0; tot["payroll stands"] += stands
            if stands and ret + 0.03 < b[i] < pay - 0.03: tot["old between"] += 1
            files = bool(c["student_loan_repaid_through_tax_return"][i])
            un = sum(c[n][i] for n in NAMES[3:7]) + max(0, c["jsa_contrib"][i])
            why = []
            if files:
                if c["pension_contributions_relief"][i] > 0: why.append("pension relief")
                if p.get("payroll_giving"): why.append("payroll giving")
                if stands and c["trade_loss_relief_against_general_income"][i] > 0: why.append("trading loss")
                if stands and p.get("employment_expenses"): why.append("expenses")
                if stands and c["ni_class_1_income"][i] > c["employment_income"][i] + p.get("statutory_sick_pay", 0) + .05: why.append("sacrifice>2000")
            else:
                if un > 2000: why.append("unearned>2000")
                if c["taxable_pension_income"][i] > 0 or abs(c["taxable_social_security_income"][i] - sum(c[n][i] for n in ("esa_contrib_reported", "jsa_contrib", "incapacity_benefit"))) > .01: why.append("pension/benefit")
                if p.get("employment_expenses"): why.append("expenses")
                if c["ni_class_1_income"][i] > c["employment_income"][i] + p.get("statutory_sick_pay", 0) + .05: why.append("sacrifice>2000")
            if y < {"PLAN_2": 2016, "POSTGRADUATE": 2019}.get(p["student_loan_plan"], 0): why = ["NOTHING DUE YET"]
            if min(c["jsa_contrib"][i], c["incapacity_benefit"][i]) < 0: why = ["NEGATIVE BENEFIT"]; tot["neg"] += 1
            if "student_loan_payroll_deductions" in p: why = ["P60 ENTERED"]; tot["p60 entered"] += 1
            if y < {"PLAN_2": 2016, "POSTGRADUATE": 2019}.get(p["student_loan_plan"], 0): why = ["NOTHING DUE YET"]
            key = ("STANDS" if stands else "return" if files else "payroll", "+".join(why) or ("pence" if not files else "nothing"))
            if abs(ia[i] - ib[i]) > 1e-7: tot["interest " + key[0]] += 1; peak["interest"] = max(peak.get("interest", 0), abs(ia[i] - ib[i]))
            if abs(d) < 0.005: tot["same"] += 1; continue
            hk[h["kind"]] += 1
            k = kinds.setdefault(key, [0, 0, 0.0, 0.0, set()])
            k[0 if d < 0 else 1] += 1; k[2] = min(k[2], d); k[3] = max(k[3], d); k[4].add(y)
        if y == 2026 and name == "own-a":
            V = new.tax_benefit_system.variables
            for n in sorted(V):
                if n in ("plan_2_interest_rate", "student_loan_interest_rate", "student_loan_repaid_through_tax_return", "files_tax_return"): continue
                try: u, w = np.asarray(new.calculate(n, y)), np.asarray(old.calculate(n, y))
                except Exception: other["ERR"] += 1; continue
                if len(u) == len(people) and u.dtype.kind in "fiub":
                    neg = np.array([min(q.get("jsa_contrib_reported", 0), q.get("incapacity_benefit", 0)) < 0 for _, q in people])
                    if n in ("carers_allowance", "carer_support_payment"): assert (u[~neg] == w[~neg]).all()
                if u.dtype.kind in "fiub" and not np.allclose(u.astype(float), w.astype(float), atol=0.02, rtol=1e-6, equal_nan=True): other[n] += 1
                elif u.dtype.kind not in "fiub" and (u.astype(str) != w.astype(str)).any(): other[n] += 1
    def row(k):
        route, why = k; w = set(why.split("+"))
        if why == "NEGATIVE BENEFIT": return "negative"
        if why == "P60 ENTERED": return "p60 entered"
        if why == "NOTHING DUE YET": return "nothing due yet"
        if route == "payroll":
            if why == "pence": return why
            if "sacrifice>2000" in w: return "sacrifice"
            if "expenses" in w: return "expenses"
            return why
        if route == "return": return why
        return "loss" if "trading loss" in w else "no loss: " + why
    rows = {}
    for k, v in kinds.items():
        q = rows.setdefault(k[0] + " " + row(k), [0, 0, 0.0, 0.0, 9999, 0])
        q[0] += v[0]; q[1] += v[1]; q[2] = round(min(q[2], v[2]), 2); q[3] = round(max(q[3], v[3]), 2); q[4] = min(q[4], *v[4]); q[5] = max(q[5], *v[4])
    everything = [YEARS[part::16], len(homes), len(bad), dict((k, int(v)) for k, v in tot.items()), {k: float(v) for k, v in peak.items() if k.startswith("u ") or k == "interest"}, rows, [str(x)[:420] for x in bad[:6]], sorted(other) if YEARS[part] == 2026 else []]
    import os, tempfile
    D = Path(tempfile.gettempdir()) / "zz_compare_parts"; D.mkdir(exist_ok=True)
    (D / f"{part}.tmp").write_text(json.dumps(everything)); os.replace(D / f"{part}.tmp", D / f"{part}.json")
    done = sorted(D.glob("*.json"))
    if len(done) < 16: return
    try: os.close(os.open(D / "lock", os.O_CREAT | os.O_EXCL))
    except FileExistsError: return
    T, R, pk, years, wrong, others = collections.Counter(), {}, {}, [], [], []
    for f in done:
        yy, n, nb, tt, p2, rr, bd, ot = json.loads(f.read_text())
        years += yy; T.update(tt); wrong += bd; others += ot; T["BAD"] += nb
        for k2, v2 in p2.items(): pk[k2] = max(pk.get(k2, 0), v2)
        for k2, v in rr.items():
            q = R.setdefault(k2, [0, 0, 0.0, 0.0, 9999, 0]); q[:] = [q[0] + v[0], q[1] + v[1], min(q[2], v[2]), max(q[3], v[3]), min(q[4], v[4]), max(q[5], v[5])]
    lines = [f"YEARS {sorted(years)} homes {n}"] + [f"T {k2} = {v}" for k2, v in sorted(T.items())]
    lines = [lines[0]] + [" | ".join(lines[1:][z:z + 6]) for z in range(0, len(lines) - 1, 6)]
    lines += [f"PEAK {k2} = {v}" for k2, v in sorted(pk.items())] + [f"ROW {k2} {v}" for k2, v in sorted(R.items())]
    lines += ["BAD " + x[:380] for x in wrong[:12]]
    o = " ".join(others); lines += ["OTHER " + o[z:z + 370] for z in range(0, len(o), 370)][:20]
    pytest.fail("\n".join(lines), pytrace=False)
