#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_unstated_benefit.py policyengine_uk/tests/test_pension_boundary_inputs.py policyengine_uk/tests/test_pension_credit_housing_costs.py policyengine_uk/tests/test_pension_credit_unclaimed_state_pension.py policyengine_uk/tests/test_pensioner_personal_allowance.py policyengine_uk/tests/test_state_pension_deferral.py policyengine_uk/tests/test_state_pension_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
