#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/social_security_scotland/winter_heating_payment.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland/scottish_carer_supplement.yaml policyengine_uk/tests/policy/baseline/gov/dwp/cold_weather_payment.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/legacy_award_readers policyengine_uk/tests/policy/baseline/household/income/winter_heating_payments_in_income.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_check_3267.py policyengine_uk/tests/test_held_esa_award_follows_its_reporter.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_disable_simulated_benefits_benefit_cap.py policyengine_uk/tests/test_disable_simulated_benefits_winter_heating.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_esa_income_held_outside_award.py policyengine_uk/tests/test_cold_weather_payment.py policyengine_uk/tests/test_winter_heating_payment_properties.py policyengine_uk/tests/test_claimant_or_partner_awards_entered_directly.py policyengine_uk/tests/test_esa_income_abolition_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
