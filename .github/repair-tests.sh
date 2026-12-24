#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/cold_weather_payment.yaml policyengine_uk/tests/policy/baseline/gov/gov_spending.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/charges/winter_fuel_payment_charge.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland/child_winter_heating_payment.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland/pawhp.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland/september_cpi_uprating.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland/winter_heating_payment.yaml policyengine_uk/tests/policy/baseline/household/income/winter_heating_payments_in_income.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_housing_benefit_savings_credit_only_properties.py policyengine_uk/tests/test_property_income_properties.py policyengine_uk/tests/test_trading_loss_properties.py policyengine_uk/tests/test_winter_fuel_payment_charge_means_tests_properties.py policyengine_uk/tests/test_winter_heating_payment_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
