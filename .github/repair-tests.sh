#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/code_health policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit policyengine_uk/tests/policy/baseline/gov/dwp/universal_credit policyengine_uk/tests/policy/baseline/gov/social_security_scotland policyengine_uk/tests/policy/baseline/gov/treasury policyengine_uk/tests/policy/baseline/gov/dfe policyengine_uk/tests/policy/baseline/gov/hmrc/tax_free_childcare -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_childcare_grant_tax_free_childcare.py policyengine_uk/tests/test_tax_free_childcare_dates.py policyengine_uk/tests/test_uc_tax_free_childcare_choice.py policyengine_uk/tests/test_childcare_grant.py policyengine_uk/tests/test_childcare_grant_projection.py policyengine_uk/tests/test_uc_carer_element_award_properties.py policyengine_uk/tests/test_uc_first_reclaim.py policyengine_uk/tests/test_uc_initial_transitional_element.py policyengine_uk/tests/test_uc_deduction_flag_properties.py policyengine_uk/tests/test_working_parent_hours_leave.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_behavioral_responses.py policyengine_uk/tests/test_measurement_branches.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_boarder_lodger_rent_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
