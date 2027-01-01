#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_dataset_fiscal_year.py policyengine_uk/tests/test_income_tax_2015_parameters.py policyengine_uk/tests/test_lbtt_first_buyers_relief_is_optional.py policyengine_uk/tests/test_legacy_benefit_parameters.py policyengine_uk/tests/test_removed_state_pension_age_parameters.py policyengine_uk/tests/test_sdlt_dated_schedule_properties.py policyengine_uk/tests/test_sdlt_purchase_schedules.py policyengine_uk/tests/test_household_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
