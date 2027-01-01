#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_non_dep_pension_credit.py policyengine_uk/tests/test_winter_fuel_payment_charge_means_tests_properties.py policyengine_uk/tests/test_pension_report_year.py policyengine_uk/tests/test_child_benefit_pension_charge.py policyengine_uk/tests/test_domestic_rates_uprating.py policyengine_uk/tests/test_housing_benefit_protected_allowance_uprating.py policyengine_uk/tests/test_pension_credit_prescribed_benefits_properties.py policyengine_uk/tests/test_removed_state_pension_age_parameters.py policyengine_uk/tests/test_state_pension_split_storage.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
