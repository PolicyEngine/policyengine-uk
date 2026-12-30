#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/esa_income/esa_income_student_income.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/income/uc_student_income.yaml policyengine_uk/tests/policy/baseline/gov/dfe/adult_dependants_grant/adult_dependants_grant.yaml policyengine_uk/tests/policy/baseline/gov/dfe/bursary_fund_16_to_19/bursary_fund_16_to_19.yaml policyengine_uk/tests/policy/baseline/gov/dfe/care_to_learn/care_to_learn.yaml policyengine_uk/tests/policy/baseline/gov/dfe/care_to_learn/care_to_learn_eligible.yaml policyengine_uk/tests/policy/baseline/gov/dfe/care_to_learn/care_to_learn_history.yaml policyengine_uk/tests/policy/baseline/gov/dfe/childcare_grant/assessed_income.yaml policyengine_uk/tests/policy/baseline/gov/dfe/childcare_grant/childcare_grant.yaml policyengine_uk/tests/policy/baseline/gov/dfe/disabled_students_allowance/disabled_students_allowance.yaml policyengine_uk/tests/policy/baseline/gov/dfe/education_maintenance_allowance/northern_ireland.yaml policyengine_uk/tests/policy/baseline/gov/dfe/education_maintenance_allowance/scotland.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_student_contribution_sharing.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
