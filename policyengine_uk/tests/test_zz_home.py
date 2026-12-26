"""Throwaway: one home, step by step."""
import numpy as np
from policyengine_uk import Simulation
from policyengine_uk.tests.zz_homes import homes, situation
from policyengine_uk.tests.zz_law import LAST, results
from policyengine_uk.utils.uc_award_periods import split_year, in_each_part_of_the_year

NAMES = ["universal_credit", "universal_credit_pre_benefit_cap", "uc_maximum_amount", "uc_income_reduction", "uc_earned_income_before_work_allowance", "uc_earned_income", "uc_unearned_income", "uc_work_allowance", "uc_child_element", "uc_childcare_element", "uc_disability_elements", "uc_standard_allowance", "uc_housing_costs_element", "council_tax_benefit", "simulated_council_tax_reduction_benunit", "oxford_council_tax_reduction", "council_tax_reduction_applicable_income", "council_tax_reduction_household_has_simulated_claim", "council_tax_reduction_scheme_supported", "council_tax_reduction_joint_liability_share", "oxford_council_tax_reduction_non_dep_deductions", "council_tax_reduction_tax_deduction", "tax_free_childcare", "forgoes_universal_credit_for_tax_free_childcare"]


def test_home():
    drawn = [h for h in homes(700, 55) if not any("universal_credit" in u for u in h[1].values())][14:15]
    b, h, law, awards, chosen, _ = results(drawn)
    out = [str(awards), str(chosen)]
    sims = [LAST["here"], *LAST["states"]]
    for n in NAMES:
        out.append(f"{n} " + " ".join(f"{np.asarray(s.calculate(n, 2021, map_to='benunit'), float).sum():.4f}" for s in sims))
    s = LAST["here"]
    from policyengine_core.periods import period
    P = period(2021)
    fam = s.populations["benunit"]
    out.append(str([(m.tolist(), a.tolist()) for m, a in split_year(fam, P, s.tax_benefit_system.parameters)]))
    out.append(str(in_each_part_of_the_year(fam, P, s.tax_benefit_system.parameters, "council_tax_benefit", lambda: np.ones(fam.count, bool))))
    raise AssertionError("\n".join(out))
