#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_afip_uprating.py policyengine_uk/tests/test_carers_allowance_earnings_limit_projection.py policyengine_uk/tests/test_domestic_rates_uprating.py policyengine_uk/tests/test_excise_quantity_projection.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_minimum_wage_projection.py policyengine_uk/tests/test_pension_credit_guarantee_reform_projections.py policyengine_uk/tests/test_population_vintage.py policyengine_uk/tests/test_residential_property_uprating.py policyengine_uk/tests/test_scottish_benefit_uprating.py policyengine_uk/tests/test_state_pension_subset.py policyengine_uk/tests/test_student_loan_plan_uprating.py policyengine_uk/tests/test_water_bills_growth.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
