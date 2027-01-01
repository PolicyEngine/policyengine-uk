#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_northern_ireland_start_properties.py policyengine_uk/tests/test_disable_simulated_benefits_benefit_cap.py policyengine_uk/tests/test_scottish_welsh_ctr_income.py policyengine_uk/tests/test_uc_earnings_thresholds.py policyengine_uk/tests/test_uc_transitional_protection.py policyengine_uk/tests/test_council_tax_reduction_maintenance_wpa.py policyengine_uk/tests/test_scottish_benefit_uprating.py policyengine_uk/tests/test_tax_free_childcare_dates.py policyengine_uk/tests/test_uc_non_dep_pension_credit.py policyengine_uk/tests/test_benefit_cap_uc_and_hb_properties.py policyengine_uk/tests/test_esa_income_universal_credit_claim_properties.py policyengine_uk/tests/test_september_cpi_uprating_properties.py policyengine_uk/tests/test_uc_employment_expenses.py policyengine_uk/tests/test_uc_unearned_miscellaneous_income_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
