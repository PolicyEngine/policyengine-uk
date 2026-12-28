import numpy as np

from policyengine_uk.tests.test_low_earners_pension_payment import PAYMENT, simulate, worker


def test_one(monkeypatch):
    out = []
    seen = []
    import sys

    simulate(2029, [worker(1, 0)])
    formula = simulate(2029, [worker(1, 0)]).tax_benefit_system.variables[PAYMENT].formulas
    space = list(formula.values())[0].__globals__
    plain = space["person_variable_with_inputs"]

    def spy(sim, period, inputs, output, **k):
        r = plain(sim, period, inputs, output, **k)
        seen.append(getattr(output, "__name__", "?") + " " + " ".join(f"{float(np.asarray(x)[0]):.3f}" for x in r))
        return r

    monkeypatch.setitem(space, "person_variable_with_inputs", spy)
    for year, v, d, w, c in [(2029, 4.76, 12_801.75, 52_428.69, 42_481.21), (2029, 0, 12_801.75, 52_428.69, 42_481.21), (2029, 5, 12_801.75, 52_428.69, 42_481.21), (2029, 500, 12_801.75, 52_428.69, 42_481.21),
                             (2028, 4.76, 12_801.75, 52_428.69, 42_481.21), (2027, 4.76, 12_801.75, 52_428.69, 42_481.21), (2026, 4.76, 12_801.75, 52_428.69, 42_481.21), (2029, 4.76, 0, 52_428.69, 42_481.21), (2029, 4.76, 5_000, 53_000, 43_000)]:
        seen.clear()
        sim = simulate(year, [worker(w, c, savings_interest_income=v, dividend_income=d)], "NORTHERN_IRELAND")
        pay = float(sim.calculate(PAYMENT, year)[0])
        parts = [f"{n}={float(sim.calculate(n, year)[0]):.2f}" for n in ("taxable_employment_income", "net_income", "pension_contributions_relief", "income_tax_pre_charges", "marriage_allowance_relinquished", "earned_taxable_income", "pension_annual_allowance_chargeable_amount", "child_benefit", "personal_pension_contributions_tax")]
        out.append(f"{year} v={v} d={d} w={w}: {pay:.2f} | " + " ".join(parts) + " || " + "; ".join(seen))
    raise AssertionError("\n".join(out))
