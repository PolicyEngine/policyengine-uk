#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_adjusted_net_income_pension_relief.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_entered_couple_age_gap.py policyengine_uk/tests/test_housing_benefit_protected_allowance_uprating.py policyengine_uk/tests/test_pension_credit_carer_addition_rates.py policyengine_uk/tests/test_pension_credit_notional_class2.py policyengine_uk/tests/test_pension_growth_after_2034.py policyengine_uk/tests/test_qualifying_young_person_terminal_date_properties.py policyengine_uk/tests/test_september_cpi_uprating_properties.py policyengine_uk/tests/test_state_pension_split_periods.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_vehicle_tax_entered_none.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
