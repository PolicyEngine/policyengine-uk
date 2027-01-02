#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/tax_credits policyengine_uk/tests/policy/baseline/gov/dwp/tax_credits_school_leavers_and_september.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/tax_credits policyengine_uk/tests/policy/baseline/finance/benefit/family/tax_credits_audit.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/tax_credits_claimants_and_children.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/tax_credits.yaml policyengine_uk/tests/code_health -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
