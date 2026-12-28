import builtins

from policyengine_uk.tests.test_low_earners_pension_payment import PAYMENT, simulate, worker


def test_one():
    out = []
    for v in (4.76, 5):
        builtins.LOG = []
        sim = simulate(2029, [worker(52_428.69, 42_481.21, savings_interest_income=v, dividend_income=12_801.75)], "NORTHERN_IRELAND")
        out.append(f"v={v}: {float(sim.calculate(PAYMENT, 2029)[0]):.2f} || " + "; ".join(builtins.LOG))
    raise AssertionError("\n".join(out))
