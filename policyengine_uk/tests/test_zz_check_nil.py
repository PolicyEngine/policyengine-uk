"""Throwaway check: not for the pull request."""

import hashlib

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
NATIONS = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
OUT = [
    "uc_individual_earned_income_before_mif",
    "uc_unearned_income",
    "universal_credit",
    "income_tax",
    "housing_benefit",
    "pension_credit",
    "council_tax_reduction",
    "council_tax_reduction_applicable_income",
    "is_uc_benefit_cap_exempt_earnings",
    "tax_credits",
    "household_net_income",
]
PARTS = [
    "miscellaneous_income_from_overseas_pensions",
    "miscellaneous_income_from_trusts",
    "miscellaneous_income_from_royalties",
]


@pytest.mark.parametrize("year", [2022, 2024, 2025, 2026, 2029])
@pytest.mark.parametrize("entered", [False, True])
def test_nil(year, entered):
    n = 1500
    rng = np.random.default_rng(year)
    people, benunits, households = {}, {}, {}
    for i in range(n):
        m = [f"a{i}", f"b{i}", f"c{i}"]
        people[m[0]] = {"age": {year: int(rng.integers(20, 80))}}
        people[m[1]] = {"age": {year: int(rng.integers(20, 80))}}
        people[m[2]] = {"age": {year: 5}}
        benunits[f"u{i}"] = {
            "members": m,
            "would_claim_uc": {year: bool(i % 4)},
            "claims_all_entitled_benefits": {year: True},
        }
        households[f"h{i}"] = {
            "members": m,
            "country": {year: NATIONS[i % 4]},
            "council_tax": {year: 1500},
        }
    sim = Simulation(
        situation=dict(people=people, benunits=benunits, households=households)
    )
    k = 3 * n
    adult = np.arange(k) % 3 < 2
    trade = rng.integers(0, 100001, k)
    odd = np.maximum(0, 100000 - trade + rng.integers(-2, 3, k))
    odd = np.where(rng.random(k) < 0.4, rng.integers(0, 600000, k), odd)
    more = np.where(rng.random(k) < 0.5, 0, rng.integers(-50000, 300000, k))
    vals = dict(
        employment_income=rng.integers(0, 3000000, k) * (rng.random(k) < 0.7),
        employment_income_tax_paid=np.where(
            rng.random(k) < 0.5, rng.integers(0, 200000, k), -100
        ),
        self_employment_income=trade * (rng.random(k) < 0.6),
        miscellaneous_income=odd + more,
        income_not_otherwise_charged=odd,
    )
    for name, v in vals.items():
        sim.set_input(name, year, np.where(adult, v, 0) / 100)
    if entered:
        assert all(p in sim.tax_benefit_system.variables for p in PARTS)
        for p in PARTS:
            sim.set_input(p, year, np.zeros(k))
    out = []
    for v in OUT:
        a = np.asarray(sim.calculate(v, year))
        out.append(
            hashlib.sha256(a.tobytes()).hexdigest()[:8]
            + f"/{a.astype(float).sum():.0f}"
        )
    raise AssertionError(
        f"RESULT {year} {'nil' if entered else 'none'} " + " ".join(out)
    )
