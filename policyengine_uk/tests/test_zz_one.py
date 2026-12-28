import numpy as np

from policyengine_uk.tests.test_low_earners_pension_payment import PAYMENT, simulate, worker


def test_one(monkeypatch):
    out = []
    seen = []
    import sys

    simulate(2029, [worker(1, 0)])
    import gc

    spaces = [x for x in gc.get_objects() if type(x) is dict and "payment_to" in x and "rate_position" in x and "person_variable_with_inputs" in x]
    out.append(f"modules {len(spaces)}")
    space = spaces[0]
    plain = space["person_variable_with_inputs"]

    def spy(sim, period, inputs, output, **k):
        r = plain(sim, period, inputs, output, **k)
        seen.append(getattr(output, "__name__", "?") + " " + " ".join(f"{float(np.asarray(x)[0]):.3f}" for x in r))
        return r

    [monkeypatch.setitem(x, "person_variable_with_inputs", spy) for x in spaces]
    for year, v, d, w, c in [(2029, 4.76, 12_801.75, 52_428.69, 42_481.21), (2029, 5, 12_801.75, 52_428.69, 42_481.21), (2029, 4.76, 12_801.75, 52_428.69, 0), (2029, 5, 12_801.75, 52_428.69, 0), (2029, 4.75, 12_801.75, 52_428.69, 0), (2029, 4.77, 12_801.75, 52_428.69, 0)]:
        seen.clear()
        sim = simulate(year, [worker(w, c, savings_interest_income=v, dividend_income=d)], "NORTHERN_IRELAND")
        pay = float(sim.calculate(PAYMENT, year)[0])
        parts = [f"{n}={float(sim.calculate(n, year)[0]):.4f}" for n in ("net_income", "allowances", "income_tax_pre_charges", "earned_income_tax", "savings_income_tax", "dividend_income_tax", "received_allowances_savings_income", "received_allowances_dividend_income", "received_allowances_earned_income", "earned_taxable_income")]
        out.append(f"{year} v={v} c={c}: {pay:.2f} | " + " ".join(parts) + " || " + "; ".join(seen))
    raise AssertionError("\n".join(out))
