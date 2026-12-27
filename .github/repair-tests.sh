#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dfe/childcare_grant policyengine_uk/tests/policy/baseline/gov/dfe/care_to_learn policyengine_uk/tests/policy/baseline/gov/social_security_scotland/pawhp.yaml policyengine_uk/tests/policy/baseline/gov/dwp/winter_fuel_payment policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/allowances/marriage_allowance.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_choices_between_equals_order.py policyengine_uk/tests/test_winter_heating_payment_properties.py policyengine_uk/tests/test_winter_heating_qualifying_week.py policyengine_uk/tests/test_pensioner_cost_of_living_payment.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_childcare_grant.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_marriage_allowance_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
