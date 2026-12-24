import numpy as np, pytest
from policyengine_uk import Simulation, Scenario

def sim(cases, year=2026, reform=None):
    """cases: list of (people dicts, benunit dict, household dict); all people of a case in one unit unless 'unit' key"""
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (people, bu, hh) in enumerate(cases):
        names = []
        units = {}
        for j, p in enumerate(people):
            p = dict(p); u = p.pop("unit", 0); n = f"p{i}_{j}"; names.append(n)
            s["people"][n] = {k: {year: v} for k, v in p.items()}
            units.setdefault(u, []).append(n)
        for u, m in units.items():
            s["benunits"][f"b{i}_{u}"] = {"members": m, "would_claim_uc": {year: False}, **{k: {year: v} for k, v in bu.items()}}
        s["households"][f"h{i}"] = {"members": names, "council_tax": {year: 2000}, "savings": {year: 0}, "country": {year: "ENGLAND"}, **{k: {year: v} for k, v in hh.items()}}
    return Simulation(situation=s, scenario=reform) if reform else Simulation(situation=s)

def show(title, cases, variables, year=2026, reform=None):
    s = sim(cases, year, reform); out = [f"## {title} {year}"]
    for v in variables:
        out.append(f"  {v}: " + " ".join(f"{float(x):.2f}" for x in np.asarray(s.calculate(v, year), float)))
    return out

T = "discretionary_trust_payments"
def test_report():
    o = []
    # P1 negative
    o += show("neg", [([dict(age=40, **{T: -5500})], dict(would_claim_uc=True, claims_all_entitled_benefits=True, uc_deduction_rate=0, uc_housing_costs_element=0), {})],
      ["discretionary_trust_income", "discretionary_trust_tax_credit", "uc_unearned_income", "universal_credit", "housing_benefit_non_dep_gross_income", "council_tax_reduction_non_dep_gross_income"])
    pc = ["income_tax_before_winter_fuel_payment_charge", "legacy_means_test_deducted_income_tax", "pension_credit_employment_income_tax", "pension_credit_self_employment_income_tax", "pension_credit_earnings_disregard", "pension_credit_income", "pension_credit", "council_tax_reduction_tax_deduction"]
    A = [([dict(age=75, private_pension_income=13000, employment_income=1000, attendance_allowance=3000, **{T: 22000})], {}, {}),
         ([dict(age=75, private_pension_income=45000, employment_income=250, savings_interest_income=2000, **{T: 5500})], {}, {}),
         ([dict(age=75, private_pension_income=15000, self_employment_income=2000, **{T: 22000})], {}, {}),
         ([dict(age=75, private_pension_income=3000, employment_income=250, **{T: 5500})], {}, {}),
         ([dict(age=75, private_pension_income=15000, employment_income=250, savings_interest_income=2000, **{T: 5500})], {}, {}),]
    o += show("PC: rep1 rep2(45k) profit pensionerCTR(3k) rep536", A, pc)
    hb = ["legacy_means_test_deducted_income_tax", "housing_benefit_net_earnings", "housing_benefit_applicable_income", "income_support_applicable_income"]
    B = [([dict(age=40, private_pension_income=3000, employment_income=250, **{T: t})], {}, {}) for t in (0, 5500, 22000)]
    B += [([dict(age=40, private_pension_income=8000, employment_income=15000, savings_interest_income=2000, **{T: t})], {}, {}) for t in (0, 5500)]
    o += show("HB/IS t=0,5500,22000; report2086 t=0,5500", B, hb)
    # Part 2 retained property/interest with payment
    def p2(src, t, pen, amt=5000):
        return ([dict(age=75, private_pension_income=pen, **{src: amt, T: t}, part_2_capital_income=amt, part_2_capital_income_source=src.upper(), part_2_capital_value=11000)], dict(would_claim_pc=False), {})
    C = [p2(s, t, 10000) for s in ("property_income", "savings_interest_income", "other_investment_income", "miscellaneous_income") for t in (0, 5500, 22000)]
    o += show("PART2 property/savings/other/misc x t=0,5500,22000", C, ["legacy_means_test_deducted_income_tax", "pension_credit_income", "housing_benefit_applicable_income", "council_tax_reduction_tax_deduction", "council_tax_reduction_applicable_income"])
    # capital income beside pay
    for age in (40, 75):
        D = [([dict(age=age, employment_income=w, private_pension_income=p, **{src: a, T: t})], dict(would_claim_pc=False), {}) for (w, p, src, a) in ((5000, 0, "property_income", 20000), (5000, 0, "property_income", 6000), (250, 3000, "savings_interest_income", 6000), (5000, 0, "savings_interest_income", 12000), (9000, 0, "dividend_income", 6000)) for t in (0, 5500, 22000)]
        o += show(f"CAPITAL beside pay age {age} (t=0,5500,22000 per group: prop20k prop6k int6k int12k div6k)", D, ["legacy_means_test_deducted_income_tax", "pension_credit_income", "housing_benefit_applicable_income", "income_support_applicable_income", "council_tax_reduction_tax_deduction"])
    pytest.fail("\n" + "\n".join(o), pytrace=False)

def test_limits():
    o = []
    # wages + payment/0.55 exactly at each limit
    pays = np.arange(11, 22001, 11 * 7, dtype=float)
    for limit in (12570, 50270, 60000, 100000):
        q = [p for p in pays if limit - p / .55 >= 0]
        s = sim([([dict(age=40, employment_income=round(limit - p / .55, 2), **{T: p}), dict(age=2)], dict(would_claim_child_benefit=True), {}) for p in q])
        ani = np.asarray(s.calculate("adjusted_net_income", 2026), float)[::2]
        g = np.asarray(s.calculate("discretionary_trust_income", 2026), float)[::2]
        pa = np.asarray(s.calculate("personal_allowance", 2026), float)[::2]
        tax = np.asarray(s.calculate("income_tax", 2026), float)[::2]
        o.append(f"limit {limit}: n={len(q)} ani max-over {ani.max()-limit:.6f} min {ani.min()-limit:.6f} over={(ani>limit).sum()} gross err {np.abs(g-np.array(q)/.55).max():.6f} PA {pa.min()} {pa.max()} tax {tax.min():.4f} {tax.max():.4f}")
        for v in ("child_benefit_hitc_charge" , "CB_HITC", "tax_free_childcare_eligible", "tax_free_childcare_meets_income_requirements", "marriage_allowance", "childcare_offer_for_wales_eligible"):
            try:
                x = np.asarray(s.calculate(v, 2026), float); o.append(f"   {v}: {x.min()} {x.max()} mean {x.mean():.4f}")
            except Exception as e:
                o.append(f"   {v}: {type(e).__name__}")
    pytest.fail("\n" + "\n".join(o), pytrace=False)
