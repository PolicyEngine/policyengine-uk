#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_carer_income_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_earnings_disregard_properties.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_housing_benefit_credited_couples.py policyengine_uk/tests/test_housing_benefit_minimum_joint_tenants.py policyengine_uk/tests/test_housing_benefit_unused_bedrooms.py policyengine_uk/tests/test_marriage_allowance_cps_switch.py policyengine_uk/tests/test_pension_credit_child_amount_tax_credit_properties.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
