#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_overlapping_benefits.yaml policyengine_uk/tests/policy/baseline/gov/dwp/state_pension policyengine_uk/tests/policy/baseline/gov/dwp/state_pension_age_addition.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland/carer_support_payment_overlapping_benefits.yaml policyengine_uk/tests/code_health -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_state_pension_computed_export.py policyengine_uk/tests/test_state_pension_split_properties.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_state_pension_components.py policyengine_uk/tests/test_state_pension_split_refresh.py policyengine_uk/tests/test_state_pension_split_storage.py policyengine_uk/tests/test_state_pension_split_periods.py policyengine_uk/tests/test_state_pension_subset.py policyengine_uk/tests/test_state_pension_split_type.py policyengine_uk/tests/test_input_dataframe_export.py policyengine_uk/tests/test_input_dataframe_data_year.py policyengine_uk/tests/test_category_d_state_pension.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
