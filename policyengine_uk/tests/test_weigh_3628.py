"""Prints a comparison and then fails on purpose. Not for merging."""

import numpy as np

from policyengine_uk.tests.weigh_3628_homes import *


def test_look():
    out = ["E  start"]
    homes = draw(1, 8, ["SCOTLAND"])
    for setting in ("main", "pr", "eased_uplift", "floor_55"):
        s = run(homes, 2021, setting)
        p = s.tax_benefit_system.parameters(2021)
        m = p.gov.dwp.universal_credit.means_test
        out.append(f"{setting} {m.minimum_income_floor.suspended_months} {m.reduction_rate} {m.work_allowance.with_housing}")
        for v in (
            "uc_mif_applies",
            "uc_individual_earned_income",
            "uc_individual_earned_income_before_mif",
            "uc_is_in_gainful_self_employment",
            "hours_worked",
            "self_employment_income",
            "is_uc_assessed_claimant",
            "claims_universal_credit",
            "uc_maximum_amount",
            "uc_income_reduction",
            "universal_credit",
        ):
            x = np.asarray(s.calculate(v, 2021)).astype(float)
            out.append(f"{v} {[round(float(i)) for i in x[:14]]}")
    raise AssertionError("\n".join(out))
