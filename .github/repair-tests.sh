#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_capital_share_components.py policyengine_uk/tests/test_housing_benefit_universal_credit_passport_properties.py policyengine_uk/tests/test_savings_credit_eligibility.py policyengine_uk/tests/test_pension_credit_reported_capital_properties.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_savings_credit_only_receipt_properties.py policyengine_uk/tests/test_housing_benefit_accommodation_dates_properties.py -k 'not test_unitemised_inputs_match' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
