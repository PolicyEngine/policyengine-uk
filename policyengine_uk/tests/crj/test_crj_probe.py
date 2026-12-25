import numpy as np, pytest
from policyengine_uk.tests.crj.crj_common import *
YEARS = [2015, 2016, 2018, 2020, 2022, 2023, 2026, 2029]
NI = "gov.hmrc.national_insurance."
PT, UEL = NI + "class_1.employee_scale[1].threshold", NI + "class_1.employee_scale[2].threshold"
ADD = NI + "class_1.employee_scale[2].rate"
LPL, UPL = NI + "class_4.contribution_scale[1].threshold", NI + "class_4.contribution_scale[2].threshold"
BR = "gov.hmrc.income_tax.rates.uk[0].rate"
INC = "gov.hmrc.income_tax.allowances.marriage_allowance.rounding_increment"
CPS = "gov.contrib.cps.marriage_tax_reforms.expanded_ma.ma_rate"
L = "gov.local_authorities."
STEPS = ["gov.dwp.universal_credit.means_test.capital.tariff_income.step", "gov.dwp.pension_credit.income.capital.tariff_income.step", "gov.dwp.ESA.income.capital.tariff_income.step", "gov.dwp.JSA.income.capital.tariff_income.step", "gov.dwp.income_support.means_test.capital.tariff_income.step", "gov.dwp.housing_benefit.means_test.capital.working_age.tariff_income.step", "gov.dwp.housing_benefit.means_test.capital.pension_age.tariff_income.step", L + "england.council_tax_reduction.pensioners.means_test.tariff_income.step"] + [L + f"{n}.council_tax_reduction.means_test.tariff_income.{a}.step" for n in ("scotland", "wales") for a in ("pensioner", "working_age")] + [L + f"{c}.council_tax_reduction.means_test.tariff_income_step" for c in ("kingston_upon_thames", "merton", "newham", "oxford", "westminster")]
AWARDS = "universal_credit pension_credit housing_benefit council_tax_reduction".split()
TARIFFS = "uc_tariff_income pension_credit_deemed_income esa_income_tariff_income jsa_income_tariff_income income_support_tariff_income housing_benefit_tariff_income council_tax_reduction_tariff_income".split()
TAX = "gift_aid_grossed_up adjusted_net_income personal_allowance income_tax capital_gains_tax CB_HITC marriage_allowance_transferable_amount marriage_allowance".split()
NIV = "ni_class_1_employee_primary ni_class_1_employee_additional ni_class_1_employee ni_class_4_main ni_class_4_maximum ni_class_4 esa_exempt_work_earnings uc_minimum_income_floor_national_insurance pension_credit_self_employment_deductions council_tax_reduction_scotland_self_employment_deductions".split()
ALL = TAX + NIV + TARIFFS + AWARDS + ["household_net_income"]
CASES = {
    "none": {}, "br.99": {BR: .99}, "br.5": {BR: .5}, "ni_open": {PT: 500, UEL: 1_000}, "step333": dict.fromkeys(STEPS, 333.33), "step.01": dict.fromkeys(STEPS, .01), "inc7": {INC: 7}, "cps7": {INC: 7, CPS: .25},
    "br1": {BR: 1}, "br1.2": {BR: 1.2}, "uel0": {UEL: 0, UPL: 0}, "cross": {PT: 1_000, UEL: 500, LPL: 25_000, UPL: 20_000}, "crossadd": {PT: 1_000, UEL: 500, LPL: 25_000, UPL: 20_000, ADD: .2, NI + "class_4.contribution_scale[2].rate": .2}, "pt10m": {PT: 10_000_000, LPL: 10_000_000},
    "step0": dict.fromkeys(STEPS, 0), "step-250": dict.fromkeys(STEPS, -250), "inc0": {INC: 0}, "inc-10": {INC: -10},
}
SAME = ["none", "br.99", "br.5", "ni_open", "step333", "step.01", "inc7", "cps7"]

def note(rec, line): rec("crj", line)
def moved(new, old):
    """how many were not a number, rose and fell"""
    bad = ~np.isfinite(old); d = np.where(bad, 0, new - np.where(bad, 0, old))
    return f"nan{bad.sum()} up{(d > .005).sum()}(max {d.max():.2f}) down{(d < -.005).sum()}(max {d.min():.2f})"

@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("case", list(CASES))
def test_main(case, year, record_property):
    try: m = run(year, CASES[case], ALL, main=True); d = digest(m)
    except ZeroDivisionError: m = None; d = "ZeroDiv"
    note(record_property, f"H {case} {year} {d}")
    if not ON_FIX: return
    f = run(year, CASES[case], ALL)
    if case in SAME:
        diff = [v for v in ALL if not np.array_equal(f[v], m[v], equal_nan=True)]
        assert not diff, diff
        assert np.isfinite(f["household_net_income"]).all()
        return
    for v in ALL: assert np.isfinite(f[v]).all() or v in ("ni_class_4_maximum",), v
    if m is None: return
    ch = {v: moved(f[v], m[v]) for v in ALL if not np.array_equal(f[v], m[v], equal_nan=True)}
    keep = {"br1": ["income_tax", "CB_HITC", "household_net_income"], "br1.2": ["gift_aid_grossed_up", "income_tax", "household_net_income"], "step0": AWARDS + ["household_net_income"], "step-250": AWARDS + ["household_net_income"]}.get(case)
    if case in ("uel0", "cross", "crossadd", "pt10m"): keep = ["ni_class_1_employee", "ni_class_4", "pension_credit", "council_tax_reduction", "household_net_income"]
    note(record_property, f"C {case} {year} " + " | ".join(f"{v[:14]} {c}" for v, c in ch.items() if keep is None or v in keep) + (" others: " + ",".join(v[:22] for v in ch if keep and v not in keep) if keep else ""))
