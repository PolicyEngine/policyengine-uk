#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/cold_weather_payment.yaml policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit policyengine_uk/tests/policy/baseline/gov/gov_spending.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_non_dependant_deduction_properties.py policyengine_uk/tests/test_rent_of_sharers_boarders_and_lodgers_properties.py policyengine_uk/tests/test_council_tax_reduction_young_person_properties.py policyengine_uk/tests/test_council_tax_reduction_claimant_properties.py policyengine_uk/tests/test_winter_heating_payment_properties.py policyengine_uk/tests/test_trading_loss_properties.py policyengine_uk/tests/test_uc_carer_element_award_properties.py policyengine_uk/tests/test_council_tax_reduction_devolved_working_age_properties.py policyengine_uk/tests/test_household_head_agreement_properties.py policyengine_uk/tests/test_cold_weather_payment.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
