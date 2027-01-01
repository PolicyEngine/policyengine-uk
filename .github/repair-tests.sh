#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_uc_and_hb_properties.py policyengine_uk/tests/test_gift_aid_charge.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_marriage_allowance_boundary_cases.py policyengine_uk/tests/test_marriage_allowance_rounding_increment.py policyengine_uk/tests/test_pension_credit_income_losses.py policyengine_uk/tests/test_savings_credit_only_receipt_properties.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
