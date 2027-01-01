#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_winter_fuel_payment_charge_ceiling_properties.py policyengine_uk/tests/test_pension_observations.py policyengine_uk/tests/test_child_benefit_entered_payer.py policyengine_uk/tests/test_cps_supplied_marriage_allowance.py policyengine_uk/tests/test_housing_benefit_pension_age_properties.py policyengine_uk/tests/test_pension_credit_carer_addition_rates.py policyengine_uk/tests/test_pension_index_ends_on_its_own_year.py policyengine_uk/tests/test_state_pension_components.py policyengine_uk/tests/test_tax_credits_state_pension_step_one_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
