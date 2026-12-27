#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dfe/childcare_grant/childcare_grant.yaml policyengine_uk/tests/policy/baseline/gov/dfe/parents_learning_allowance/parents_learning_allowance.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/childcare_element/uc_childcare_element.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/scottish_uc_childcare_cap_dates.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_wales_childcare_tax_credits.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_foster_childcare_grant.py policyengine_uk/tests/test_uc_childcare_charges.py policyengine_uk/tests/test_childcare_grant.py policyengine_uk/tests/test_childcare_grant_projection.py policyengine_uk/tests/test_uc_tax_free_childcare_choice.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_state_pension_split_storage.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
