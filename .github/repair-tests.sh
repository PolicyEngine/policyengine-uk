#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_child_maintenance_service_rates.py policyengine_uk/tests/test_childcare_birthday_receiving.py policyengine_uk/tests/test_childcare_birthday_terms.py policyengine_uk/tests/test_childcare_entitlement_floor_properties.py policyengine_uk/tests/test_childcare_funding_rates.py policyengine_uk/tests/test_cost_of_living_payment_properties.py policyengine_uk/tests/test_ctc_family_element.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_means_test_income_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
