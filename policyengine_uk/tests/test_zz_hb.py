"""A look at the tax that Housing Benefit takes off for people with dividends."""
import numpy as np
import pytest
from test_payroll_report_with_other_income import HOUSING_BENEFIT, INPUT, amount, council_tenant


def test_look():
    out = []
    for div, c in ((20_000, 8_000), (12_000, 4_000), (20_000, 2_000), (6_000, 5_000)):
        for pension in (22_500.01, 22_700, 22_900, 23_000, 23_000.01):
            row = []
            for region in ("SCOTLAND", "LONDON"):
                sim = council_tenant(region=region, year=2016, benunit={"would_claim_pc": False}, age=70, employment_income=20_000, part_2_capital_income=div, part_2_capital_value=12_000,
                                     private_pension_income=pension, dividend_income=div, personal_pension_contributions=c, **{INPUT: 1_800})
                got = amount(sim, HOUSING_BENEFIT, 2016)
                due = float(np.asarray(sim.calculate("income_tax", 2016))[0])
                row.append(f"{region[:2]} HB income {got:.2f} tax taken off {20_000 + pension + div - c / 2 - 260 - got:.2f} income tax {due:.2f} before relief {due + 0.2 * c:.2f}")
            out.append(f"K div {div} contrib {c} pension {pension}: " + " | ".join(row))
    pytest.fail("\n".join(["x"] + out), pytrace=False)
