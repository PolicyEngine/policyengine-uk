#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_marginal_rates_hold_behavioural_responses.py policyengine_uk/tests/test_marriage_allowance_election_reforms.py policyengine_uk/tests/test_marriage_allowance_tax_reduction_properties.py policyengine_uk/tests/test_pension_credit_carer_income_properties.py policyengine_uk/tests/test_pension_credit_housing_costs.py policyengine_uk/tests/test_pension_credit_late_inputs.py policyengine_uk/tests/test_pension_credit_statutory_pay_properties.py policyengine_uk/tests/test_pension_credit_war_pension_properties.py policyengine_uk/tests/test_shared_calculation_inputs.py policyengine_uk/tests/test_welsh_income_tax_branches.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
