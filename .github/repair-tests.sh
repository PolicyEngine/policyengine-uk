#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_ni_disability_mitigation.py policyengine_uk/tests/test_choices_between_equals_order.py policyengine_uk/tests/test_support_for_mortgage_interest_owners.py policyengine_uk/tests/test_carer_additional_person.py policyengine_uk/tests/test_pensioner_cost_of_living_payment.py policyengine_uk/tests/test_parental_pay_periods.py policyengine_uk/tests/test_non_dependant_by_rent.py policyengine_uk/tests/test_joint_rent_repair.py policyengine_uk/tests/test_parental_pay_carry.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
