#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_child_and_adult_definitions_properties.py policyengine_uk/tests/test_claims_all_entitled_benefits.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_program_registry.py policyengine_uk/tests/test_scottish_child_payment_changes_within_year.py policyengine_uk/tests/test_tax_credit_covid_support_payment.py policyengine_uk/tests/test_tax_credits_state_pension_step_one_properties.py policyengine_uk/tests/test_trading_loss_properties.py policyengine_uk/tests/test_uc_reg_60a_working_tax_credit_properties.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_pension_credit_prescribed_benefits_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
