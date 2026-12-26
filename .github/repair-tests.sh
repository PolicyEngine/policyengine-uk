#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/income/income_floor policyengine_uk/tests/policy/baseline/gov/treasury/cost_of_living_support -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_r.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_start_up_and_leave_end.py policyengine_uk/tests/test_temporary_awards.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_listing_order.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
