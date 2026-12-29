#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/code_health/test_parameters_have_references.py policyengine_uk/tests/test_benefit_cap_specified_benefits_properties.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_cost_of_living_payment_february_2023_award.py policyengine_uk/tests/test_ctc_family_element.py policyengine_uk/tests/test_esa_income_pension_age_properties.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_non_dependant_cycle_contracts.py policyengine_uk/tests/test_pension_credit_prescribed_benefits_properties.py policyengine_uk/tests/test_sda_overlapping_benefits.py policyengine_uk/tests/test_supplied_input_tightening.py policyengine_uk/tests/test_tax_credits_income_pennies.py policyengine_uk/tests/test_trading_loss_properties.py policyengine_uk/tests/test_uc_non_dep_pension_credit.py policyengine_uk/tests/test_wales_childcare_offer_income_sources.py policyengine_uk/tests/test_wtc_partner_exception.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
