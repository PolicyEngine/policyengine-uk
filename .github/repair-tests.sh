#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit policyengine_uk/tests/policy/baseline/gov/dwp/state_pension_increase_in_payment.yaml policyengine_uk/tests/policy/baseline/gov/dwp/state_pension_report_year.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
