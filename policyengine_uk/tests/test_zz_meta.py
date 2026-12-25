"""Checker's throwaway probe: how the result must move when one amount moves."""
import numpy as np
import pytest
from test_zz_check import HB, IS, drawn, homes_of, run

CTR = "council_tax_reduction_applicable_income"
COUNCILS = ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES", "WESTMINSTER"]


@pytest.mark.parametrize("scheme,year", [(HB, 2024), (HB, 2022), (IS, 2024), (CTR, 2025), (CTR, 2026)])
def test_moves(scheme, year):
    n = 500
    trade = scheme == CTR
    d = drawn(np.random.default_rng(year + len(scheme)), n, trade=trade)
    d["dividend_income"] = np.zeros(n)
    areas = ["LONDON"] if trade else ["LONDON", "SCOTLAND", "WALES"]

    def income(**more):
        e = {k: v.copy() for k, v in d.items()}
        for k, v in more.items():
            e[k] = e.get(k, np.zeros(n)) + v
            if k == "miscellaneous_income":
                e["income_not_otherwise_charged"] = e[k]
        return np.asarray(run(homes_of(e, n), year, areas, council=COUNCILS if trade else None).calculate(scheme, year), float)

    base = income()
    msgs = []

    def check(name, move, low, high, where=None):
        ok = np.ones(n, bool) if where is None else where
        out = ok & ((move < low - .06) | (move > high + .06))
        if out.any():
            i = int(np.argmax(out))
            msgs.append(f"{name}: {out.sum()} of {ok.sum()}, e.g. {round(float(move[i]), 2)} not in [{low},{high}] base {base[i]:.2f} {({k: float(v[i]) for k, v in d.items() if v[i]})}")

    # Where the pay left covers the report. Beyond it, more tax taken from the pay
    # leaves less to come off the pension.
    left = d["employment_income"] * .85 - (d["personal_pension_contributions"] + d["employee_pension_contributions"]) / 2
    check("report +100", income(employment_income_tax_paid=100.0) - base, -100, 0, left > d["employment_income_tax_paid"] + 100)
    check("report +5000", income(employment_income_tax_paid=5000.0) - base, -5000, 0, left > d["employment_income_tax_paid"] + 5000)
    check("pension +1", income(private_pension_income=1.0) - base, 0, 1)
    check("pension +1000", income(private_pension_income=1000.0) - base, 0, 1000)
    no_costs = d["property_finance_costs"] == 0
    check("interest +50", income(savings_interest_income=50.0) - base, 0, 0)
    check("dividends +3000", income(dividend_income=3000.0) - base, 0, 0)
    if not trade:
        # Another £3,000 of uncounted rent: nothing, where no interest is paid on a mortgage.
        check("rent +3000", income(property_income=3000.0) - base, 0, 0, no_costs)
    check("own pension payment +100", income(personal_pension_contributions=100.0) - base, -50, 45)
    pytest.fail(f"FIGURES {scheme} {year} {len(msgs)} " + "\n".join([""] + msgs), pytrace=False)


def test_figures():
    out = {}

    def one(p, year=2026, council="MERTON", var=CTR, **k):
        s = run([p if isinstance(p, list) else [p]], year, ["LONDON"], council=[council], **k)
        return [round(float(s.calculate(v, year)[0]), 2) for v in (var, "council_tax_reduction_tax_deduction")]

    b = {"age": 45, "weekly_hours": 25, "employment_income": 17_570.0, "private_pension_income": 2_000.0}
    for name, x in {"none": {}, "rep": {"employment_income_tax_paid": 1_000.0}, "rep_loss": {"employment_income_tax_paid": 1_000.0, "self_employment_income": -5_000.0},
                    "loss": {"self_employment_income": -5_000.0}, "rep_trade": {"employment_income_tax_paid": 1_000.0, "self_employment_income": 20_000.0}, "trade": {"self_employment_income": 20_000.0},
                    "rep_trade1": {"employment_income_tax_paid": 1_000.0, "self_employment_income": 1.0}}.items():
        out[name] = {c: one({**b, **x}, council=c) for c in ("MERTON", "WESTMINSTER", "OXFORD", "CAMDEN")}
    r2 = {"age": 60, "weekly_hours": 25, "employment_income": 1_000.0, "employment_income_tax_paid": 200.0, "self_employment_income": 20_000.0, "personal_pension_contributions": 38_000.0, "private_pension_income": 6_000.0}
    out["review_p2"] = {c: one(r2, council=c) for c in COUNCILS}
    s = run([[{**b, "employment_income_tax_paid": 900.0}, {**b, "self_employment_income": 9_000.0}], [r2], [{**b, "employment_income_tax_paid": 1_000.0}]], 2026, ["LONDON"], council=["WESTMINSTER", "MERTON", "OXFORD"])
    out["together"] = [round(float(x), 2) for x in s.calculate(CTR, 2026)]
    pytest.fail("\n".join(["FIGURES"] + [f"{k}: {v}" for k, v in out.items()]), pytrace=False)
