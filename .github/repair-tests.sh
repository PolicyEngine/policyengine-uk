#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_dividend_donors.py policyengine_uk/tests/test_hb_dividend_credit.py policyengine_uk/tests/test_income_tax_period_start.py policyengine_uk/tests/test_gift_aid_charge.py policyengine_uk/tests/test_recalculation_counts.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
