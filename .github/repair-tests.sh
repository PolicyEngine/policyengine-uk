#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_later_inputs_reach_grown_years.py policyengine_uk/tests/test_pension_credit_guarantee_reform_projections.py policyengine_uk/tests/test_pension_credit_notional_class2.py policyengine_uk/tests/test_pension_credit_uprating.py policyengine_uk/tests/test_savings_credit_only_receipt_properties.py policyengine_uk/tests/test_support_for_mortgage_interest_pence.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
