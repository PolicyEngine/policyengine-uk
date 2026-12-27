#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/reliefs/property_finance_cost_relief.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_basic_rate_of_100_percent.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_gift_aid.py policyengine_uk/tests/test_gift_aid_charge.py policyengine_uk/tests/test_gift_aid_means_tests.py policyengine_uk/tests/test_pension_annual_allowance_properties.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_uc_income_tax_properties.py policyengine_uk/tests/test_removed_parameter.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
