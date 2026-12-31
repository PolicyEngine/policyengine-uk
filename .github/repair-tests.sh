#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_september_repair.py policyengine_uk/tests/test_best_start_foods_early_years.py policyengine_uk/tests/test_childcare_critical_worker_income_limit.py policyengine_uk/tests/test_council_tax_reduction_wales_childcare_tax_credits.py policyengine_uk/tests/test_household_energy_payment_income_measures.py policyengine_uk/tests/test_lha_uc_maximum.py policyengine_uk/tests/test_scottish_child_payment_baby_bonus.py policyengine_uk/tests/test_uc_advance_repayment_properties.py policyengine_uk/tests/test_uc_claimant_income_properties.py policyengine_uk/tests/test_uc_deductions.py policyengine_uk/tests/test_uc_employment_expenses.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_uc_lcw_element.py policyengine_uk/tests/test_uc_property_capital.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_uc_standard_allowance_uplift.py policyengine_uk/tests/test_uc_unearned_miscellaneous_income_properties.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
