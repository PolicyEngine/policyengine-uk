"""Checker's throwaway probe: other people, order, years, supplied values."""
import numpy as np
import pytest
from test_zz_check import HB, IS, drawn, homes_of, other_tax, run


def income(p, year, var=HB, **k):
    return float(run([p] if isinstance(p, list) else [[p]], year, ["LONDON"], **k).calculate(var, year)[0])


def test_figures():
    base = {"age": 50, "weekly_hours": 25, "employment_income": 17_570.0, "private_pension_income": 2_000.0}
    out = {}
    for name, extra in {
        "none": {}, "neg1": {"employment_income_tax_paid": -1.0}, "neg5": {"employment_income_tax_paid": -5.0},
        "nil": {"employment_income_tax_paid": 0.0}, "exact_low": {"employment_income_tax_paid": 1_000.0},
        "exact_all": {"employment_income_tax_paid": 1_400.0}, "huge": {"employment_income_tax_paid": 1e6},
    }.items():
        out[name] = [round(income({**base, **extra}, y), 2) for y in (2015, 2017, 2024, 2030)]
    for y in (2026, 2027, 2028, 2029, 2030):
        s = run([[{**base, "employment_income_tax_paid": 1_000.0}]], y, ["LONDON"])
        out[f"parts{y}"] = {v[-22:]: round(float(s.calculate(v, y)[0]), 2) for v in ("income_tax", "national_insurance", "ni_class_1_employee", "housing_benefit_net_earnings", "housing_benefit_applicable_income_disregard", "pension_contributions", "legacy_benefits_miscellaneous_income", "taxable_employment_income", "personal_allowance", HB)}
    # P1 household, both orders of people, with an unrelated high earner family in the same run
    p1 = {"age": 70, "employment_income": 8_000.0, "employment_income_tax_paid": 1_600.0, "property_income": 10_000.0, "property_rental_income": 12_000.0, "property_finance_costs": 10_000.0, "dividend_income": 5_070.0, "part_2_capital_income": 15_070.0, "part_2_capital_value": 12_000.0}
    other = {"age": 45, "employment_income": 150_000.0, "employment_income_tax_paid": 100.0, "personal_pension_contributions": 30_000.0, "private_pension_income": 20_000.0}
    sim = run([[other], [p1], [other]], 2024, ["LONDON"])
    out["p1_among_others"] = [round(float(x), 2) for x in sim.calculate(HB, 2024)]
    out["p1_alone"] = [round(income(p1, 2024), 2), round(float(run([[p1]], 2024, ["LONDON"]).calculate("housing_benefit", 2024)[0]), 2)]
    out["other_alone"] = round(income(other, 2024), 2)
    # P2 couple in both orders
    a = {"age": 55, "employment_income": 82_000.0, "employment_income_tax_paid": 22_232.0}
    b = {"age": 55, "private_pension_income": 70_000.0}
    for var in (HB, IS):
        out["p2_" + var[:4]] = [round(float(run([h], 2024, ["LONDON"], {"would_claim_child_benefit": c}, child=True).calculate(var, 2024)[0]), 2) for h in ([a, b], [b, a]) for c in (False, True)]
    c = {"age": 50, "weekly_hours": 40, "employment_income": 50_270.0, "employment_income_tax_paid": 7_540.0, "private_pension_income": 2_000.0, "personal_pension_contributions": 2_000.0}
    out["p3"] = [round(income(c, 2024, v), 2) for v in (HB, IS)]
    # exactly at the basic rate limit: the contribution must raise nothing
    for d in (-1, 0, 1):
        e = {**c, "employment_income": 48_270.0 + d, "employment_income_tax_paid": 7_000.0}
        out[f"edge{d}"] = round(income(e, 2024), 2)
    # age 75: no relief on contributions
    f = {**c, "age": 76}
    out["age76"] = [round(income(f, 2024), 2), round(income({**f, "personal_pension_contributions": 0.0}, 2024), 2)]
    pytest.fail("\n".join(["FIGURES"] + [f"{k}: {v}" for k, v in out.items()]), pytrace=False)


@pytest.mark.parametrize("year", [2016, 2018, 2020, 2022, 2023, 2025, 2026, 2030])
def test_hand_rules_in_other_years(year):
    law = {2016: (11_000, 32_000, 150_000), 2018: (11_850, 34_500, 150_000), 2020: (12_500, 37_500, 150_000), 2022: (12_570, 37_700, 150_000)}.get(year, (12_570, 37_700, 125_140))
    n = 600
    d = drawn(np.random.default_rng(year), n)
    if year >= 2027:
        # Rent has rates of its own from 2027-28.
        d["sublet_income"] = np.zeros(n)
        d["property_income"] = d["property_finance_costs"] = np.zeros(n)
    if year < 2020:
        # Interest was partly an expense then.
        d["property_income"] = d["property_finance_costs"] = np.zeros(n)
    sim = run(homes_of(d, n), year, ["LONDON"])
    got = np.asarray(sim.calculate(HB, year), float)
    ni = np.asarray(sim.calculate("ni_class_1_employee", year), float)
    pa, brl, hr = law
    p = sim.tax_benefit_system.parameters(f"{year}-06-01").gov.hmrc.income_tax
    assert (p.allowances.personal_allowance.amount, p.rates.uk.thresholds[1]) == (pa, brl), (p.allowances.personal_allowance.amount, p.rates.uk.thresholds)
    bad = []
    for i in range(n):
        g = lambda k: float(d[k][i])
        if 0 < g("property_income") <= 2_500:
            continue
        pay = g("employment_income")
        half = (g("personal_pension_contributions") + g("employee_pension_contributions")) / 2
        taken = min(g("employment_income_tax_paid"), max(0, pay - ni[i] - half))
        net = max(0, pay - taken - ni[i] - half)
        inc = pay + g("private_pension_income") + g("miscellaneous_income") + max(0, g("sublet_income") - 1_040) - taken - other_tax(d, i, False, year, pa=pa, brl=brl, hr=hr) - ni[i] - half - min(260, net)
        if abs(max(0, inc) - got[i]) > .6:
            bad.append((i, round(got[i], 2), round(inc, 2), {k: float(v[i]) for k, v in d.items() if v[i]}))
    if bad:
        pytest.fail(f"{len(bad)} of {n}: " + " || ".join(map(str, bad[:6])), pytrace=False)
