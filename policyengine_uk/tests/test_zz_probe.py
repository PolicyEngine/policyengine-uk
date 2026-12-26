"""Throwaway: a look at a few homes."""
import pytest
from policyengine_uk.tests.test_pension_credit_housing_costs_by_clause import (
    BOARD, HEAD, IN_SUPPORT_GROUP, RELATIVE, claimant, deductions_and_awards, family, friend, simulate, worker)


@pytest.mark.parametrize("part", range(4))
def test_look(part):
    out = []
    esa = {"age": 24, "esa_income_reported": 130 * 52, **IN_SUPPORT_GROUP}
    for year in ((2025,), (2026,), (2027,), ())[part]:
        for label, extra in (("default", {}), ("no claim", {"would_claim_uc": False}), ("claims all", {"claims_all_entitled_benefits": True})):
            for who, person in (("ESA with", esa), ("ESA none", {k: v for k, v in esa.items() if k[:3] != "esa" or k == "esa_income_reported"})):
                sim = simulate([claimant(), family(person, **extra)], year)
                d, a = deductions_and_awards(sim, year)
                out.append(f"{year} {who} {label}: {d[0]:.2f} uc {sim.calculate('universal_credit', year)[1]:.0f} esa {sim.calculate('esa_income', year)[1]:.0f}")
    for label, son in () if part < 3 else (("boarder", {"rent_paid_as_boarder": BOARD}), ("personal", {"personal_rent": BOARD}), ("nothing", {})):
        for cost in (30, 150):
            sim = simulate([claimant(cost), worker(700, **RELATIVE, **son)], 2026, rent=200 * 52, tenure_type="RENT_FROM_HA")
            d, a = deductions_and_awards(sim, 2026)
            out.append(f"shared owner {label} {cost}: pc deduction {d[0]:.2f} hb {sim.calculate('housing_benefit', 2026)[0] / 52:.2f} pc {a[0]:.2f}")
    raise AssertionError("\n".join(out))
