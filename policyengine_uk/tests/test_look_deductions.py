"""Throwaway: an age entered after the build, with and without a reform of something else."""

import pytest

from policyengine_uk import Simulation

HIGHER = "gov.hmrc.income_tax.rates.uk[2].rate"


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_look_deductions():
    year = 2026
    lines = []
    for reform in (None, {HIGHER: {"2026-01-01.2027-12-31": 0.46}}):
        for start in (70, 35):
            simulation = Simulation(
                situation={
                    "people": {"a": {"age": {year: start}}},
                    "benunits": {
                        "b": {
                            "members": ["a"],
                            "uc_deduction_random_draw": {year: 0.2},
                            "would_claim_uc": {year: True},
                        }
                    },
                    "households": {
                        "h": {
                            "members": ["a"],
                            "region": {year: "LONDON"},
                            "tenure_type": {year: "OWNED_OUTRIGHT"},
                            "council_tax": {year: 0},
                        }
                    },
                },
                reform=reform,
            )
            simulation.set_input("age", year, [35])
            values = " ".join(
                f"{name}={simulation.calculate(name, year).item()}"
                for name in (
                    "uc_award_carries_deductions",
                    "uc_deductions",
                    "universal_credit",
                    "household_net_income",
                )
            )
            lines.append(f"reform {reform is not None}, built with {start}: {values}")
    raise AssertionError("\n" + "\n".join(lines))
