#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_budget_2026_savings_property_rates_properties.py policyengine_uk/tests/test_cps_supplied_marriage_allowance.py policyengine_uk/tests/test_housing_benefit_savings_credit_disregard_properties.py policyengine_uk/tests/test_marriage_allowance_boundary_cases.py policyengine_uk/tests/test_marriage_allowance_election_reforms.py policyengine_uk/tests/test_marriage_allowance_rounding_increment.py policyengine_uk/tests/test_removed_marriage_allowance_eligible_bands_parameter.py policyengine_uk/tests/test_savings_credit_only_receipt_properties.py policyengine_uk/tests/test_savings_nil_rate_properties.py policyengine_uk/tests/test_total_income_net_pay_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
