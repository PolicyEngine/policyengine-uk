#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_armed_forces_operations_exemption_dates.py policyengine_uk/tests/test_esa_income_held_outside_award.py policyengine_uk/tests/test_housing_benefit_savings_credit_disregard_properties.py policyengine_uk/tests/test_tax_credits_income_pennies.py policyengine_uk/tests/test_esa_income_means_test.py policyengine_uk/tests/test_housing_benefit_savings_credit_only_properties.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py policyengine_uk/tests/test_employee_ni_age_within_year.py policyengine_uk/tests/test_housing_benefit_lha_order_properties.py policyengine_uk/tests/test_oxford_council_tax_reduction_universal_credit_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
