#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/contrib/policyengine/employer_ni policyengine_uk/tests/policy/baseline/gov/hmrc/national_insurance policyengine_uk/tests/policy/baseline/gov/hmrc/pensions policyengine_uk/tests/policy/baseline/household/marginal_tax_rate_wrt_employer_cost.yaml policyengine_uk/tests/code_health -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
