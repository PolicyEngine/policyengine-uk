#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_uprating_published.py policyengine_uk/tests/test_childcare_grant_projection.py policyengine_uk/tests/test_economic_assumption_horizon.py policyengine_uk/tests/test_gambling_duty_base_projection.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_no_economic_assumptions.py policyengine_uk/tests/test_pension_credit_uprating.py policyengine_uk/tests/test_projection_horizon.py policyengine_uk/tests/test_road_fuel_volume_uprating.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_stored_birthday_projection.py policyengine_uk/tests/test_unused_annual_allowance_projection.py policyengine_uk/tests/test_water_uprating.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
