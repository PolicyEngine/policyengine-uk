import hashlib

import numpy as np
import pytest

from policyengine_uk.tests.zz_lep_draw import build, draw

NAMES = """income_tax national_insurance income_tax_pre_charges personal_allowance marriage_allowance_relinquished makes_marriage_allowance_election
uses_property_allowance property_finance_cost_relief CB_HITC child_benefit universal_credit pension_credit housing_benefit tax_credits council_tax_benefit
winter_fuel_payment winter_fuel_payment_charge scottish_child_payment state_pension personal_pension_contributions_tax student_loan_repayments
household_tax household_benefits household_net_income household_net_income_ahc real_household_net_income equiv_household_net_income gov_tax gov_spending gov_balance hbai_household_net_income
household_market_income household_gross_income in_poverty_bhc""".split()
SWITCH = "gov.hmrc.pensions.low_earners_pension_payment.in_effect"


@pytest.mark.parametrize("part", range(4))
def test_moves(part):
    out = []
    for year in range(2015 + part, 2031, 4):
        homes = draw(year, 60, 77)
        runs = {}
        base, _ = build(year, homes)
        new = "low_earners_pension_payment" in base.tax_benefit_system.variables
        runs["as is"] = base
        if new:
            runs["off"] = build(year, homes, reform={SWITCH: {"2015-01-01.2035-12-31": False}})[0]
        for name, sim in runs.items():
            arrays = {}
            for v in NAMES:
                if v in sim.tax_benefit_system.variables:
                    arrays[v] = np.asarray(sim.calculate(v, year))
            runs[name] = arrays
            digest = hashlib.sha256(b"".join(k.encode() + a.tobytes() for k, a in arrays.items())).hexdigest()[:10]
            out.append(f"{year} {name} {len(arrays)} {digest}")
        if new:
            moved = []
            for v in NAMES:
                if v in runs["off"]:
                    d = runs["as is"][v].astype(float) - runs["off"][v].astype(float)
                    if (d != 0).any():
                        moved.append(f"{v}:{(d > 0).sum()}+/{(d < 0).sum()}- [{d.min():.2f},{d.max():.2f}]")
            out.append(f"{year} moved " + (" ".join(moved) or "none"))
    raise AssertionError("\n".join(out))
