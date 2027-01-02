#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_specified_benefits_properties.py policyengine_uk/tests/test_foster_children_free_hours.py policyengine_uk/tests/test_hb_esa_claims.py policyengine_uk/tests/test_housing_benefit_credit_bedrooms.py policyengine_uk/tests/test_housing_benefit_lha_bedroom_dates.py policyengine_uk/tests/test_housing_benefit_protected_allowance_uprating.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_stored_draw_core_route.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_unrelated_household_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
