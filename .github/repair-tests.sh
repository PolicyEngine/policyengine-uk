#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/tax_credits/tax_credits_in_own_right.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/tax_credits policyengine_uk/tests/policy/baseline/finance/benefit/family/tax_credits.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/tax_credits_audit.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/tax_credits_claimants_and_children.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/tax_credits_post_migration.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/tax_credits_working_hours.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/child_tax_credit_school_leaver_routes.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/ctc_child_limit_exceptions.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/working_tax_credit_uc_claim_termination.yaml policyengine_uk/tests/policy/baseline/gov/dwp/tax_credits policyengine_uk/tests/policy/baseline/gov/hmrc/tax_free_childcare policyengine_uk/tests/policy/baseline/gov/dfe/targeted_childcare_entitlement -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_tax_credits_in_own_right.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
