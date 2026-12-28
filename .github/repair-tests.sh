#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/social_security_scotland policyengine_uk/tests/policy/baseline/gov/local_authorities/oxford policyengine_uk/tests/policy/baseline/finance/benefit/personal/carer_support_payment.yaml policyengine_uk/tests/policy/integration/carer_support_payment_age_and_earnings.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_carer_support_payment.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_additional_person.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_carer_benefits_war_widows_pension.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_carer_overlapping_benefits_properties.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_young_carer_grant.py policyengine_uk/tests/test_exact_limits_hold.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
