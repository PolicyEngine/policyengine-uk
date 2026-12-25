"""python worker.py OUT.npz YEARS COUNT REFORM: every drawn home's results under the package on PYTHONPATH."""

import sys
import time
import zlib

import numpy as np

sys.path.insert(0, sys.argv[5])
import homes as H
import policyengine_uk
from policyengine_uk import Simulation

OUT = """income_tax national_insurance ni_class_1_employee ni_class_4 ni_class_1_employer ni_employer
marriage_allowance makes_marriage_allowance_election uses_property_allowance adjusted_net_income taxable_property_income
pension_credit pension_credit_earnings_disregard working_tax_credit child_tax_credit WTC_disabled_element is_WTC_eligible
universal_credit claims_universal_credit uc_housing_costs_element uc_non_dep_deductions uc_tariff_income uc_child_element
uc_individual_disabled_child_element LHA_allowed_bedrooms housing_benefit housing_benefit_entitlement
housing_benefit_non_dep_deductions housing_benefit_applicable_income housing_benefit_LHA_allowed_bedrooms
is_housing_benefit_qualifying_parent_or_carer housing_benefit_severe_disability_premium_applies benefit_cap_reduction
council_tax_reduction simulated_council_tax_reduction_benunit council_tax_reduction_working_age_unearned_income
council_tax_reduction_working_age_applicable_income council_tax_reduction_working_age_earnings_disregard
council_tax_reduction_non_dep_deductions income_support jsa_income esa_income
student_loan_repayment maintenance_loan maintenance_loan_household_income tax_free_childcare extended_childcare_entitlement
ni_pip_supplementary_payment has_middle_or_higher_cdp_care_award meets_lha_overnight_care_condition carers_allowance
minimum_wage_category age_18_64 age_over_64 uc_work_related_group child_benefit CB_HITC winter_fuel_payment
household_benefits household_tax household_net_income hbai_household_net_income gov_spending gov_tax gov_balance""".split()
UEL = "gov.hmrc.national_insurance.class_1.employee_scale[2].threshold"
UPL = "gov.hmrc.national_insurance.class_4.contribution_scale[2].threshold"
D, L = "gov.dwp", "gov.local_authorities"
REFORMS = {
    "none": None,
    "steps": {
        p: 0
        for p in [
            f"{D}.universal_credit.means_test.capital.tariff_income.step",
            f"{D}.pension_credit.income.capital.tariff_income.step",
            f"{D}.housing_benefit.means_test.capital.working_age.tariff_income.step",
            f"{D}.housing_benefit.means_test.capital.pension_age.tariff_income.step",
            f"{L}.england.council_tax_reduction.pensioners.means_test.tariff_income.step",
            f"{L}.wales.council_tax_reduction.means_test.tariff_income.working_age.step",
            f"{L}.scotland.council_tax_reduction.means_test.tariff_income.working_age.step",
            "gov.hmrc.income_tax.allowances.marriage_allowance.rounding_increment",
        ]
    } | {"gov.contrib.cps.marriage_tax_reforms.expanded_ma.ma_rate": 0.5},
    "splitting": {
        "gov.contrib.cps.marriage_tax_reforms.marriage_neutral_it.neutralise_income_tax": True,
        "gov.contrib.conservatives.cb_hitc_household": True,
    },
    "families": {
        "gov.contrib.cps.marriage_tax_reforms.expanded_ma.remove_income_condition": True,
        "gov.contrib.conservatives.cb_hitc_household": True,
        "gov.hmrc.income_tax.allowances.personal_allowance.amount": 15000,
    },
    "basic": {"gov.hmrc.income_tax.rates.uk[0].rate": 1.0},
}


def main(out, years, count, reform):
    start, result, notes = time.time(), {}, []
    changes = REFORMS[reform]
    for year in map(int, years.split(",")):
        parts = {}
        for homes in H.draw(year, int(count)):
            if reform == "splitting":  # main stops on a home with a non-dependant
                homes = [h for h in homes if len(h["families"]) == 1]
            data, person_home, family_home = H.situation(homes, year)
            kwargs = {}
            if changes:
                kwargs["reform"] = {k: {"2015-01-01.2035-12-31": v} for k, v in changes.items()}
            # Leave out inputs that this version of the model doesn't have.
            known = getattr(main, "known", None)
            if known is None:
                known = main.known = set(Simulation(situation={"people": {"a": {"age": {year: 40}}}}).tax_benefit_system.variables)
            for group in data.values():
                for facts in group.values():
                    for name in [n for n in facts if n != "members" and n not in known]:
                        if name not in notes:
                            notes.append(name)
                        del facts[name]
            sim = Simulation(situation=data, **kwargs)
            for name in OUT:
                if name not in known:
                    continue
                values = np.asarray(sim.calculate(name, year))
                if values.dtype.kind in "OUS":  # a category: a number that is the same in every process
                    values = np.array([zlib.crc32(str(v).encode()) % 1009 for v in values])
                values = values.astype(float)
                entity = sim.tax_benefit_system.variables[name].entity.key
                index = {"person": person_home, "benunit": family_home}.get(entity, list(range(len(homes))))
                weights = np.arange(1, len(values) + 1) % 7 + 1 if name in ("minimum_wage_category", "uc_work_related_group") else 1
                total = np.zeros(len(homes))
                np.add.at(total, np.asarray(index), values * weights)
                parts.setdefault(name, []).append(total)
        for name, both in parts.items():
            result[f"{year}|{name}"] = np.concatenate(both)
        print(f"{year} {time.time() - start:.0f}s", end=" ", flush=True)
    np.savez(out, **result)
    print("left out:", notes, policyengine_uk.__file__)


main(*sys.argv[1:5])
