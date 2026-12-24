#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/tax_credits.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/tax_credits_audit.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/tax_credits_claimants_and_children.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/tax_credits_working_hours.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/working_tax_credit_uc_claim_termination.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/legacy_award_readers/passports.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_working_tax_credit_exact_hours.py policyengine_uk/tests/test_working_tax_credit_eligibility_properties.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py policyengine_uk/tests/test_severe_disability_afcs_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
