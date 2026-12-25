#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_lbtt_ltt_lease_rent_properties.py policyengine_uk/tests/test_sdlt_counted_once_properties.py policyengine_uk/tests/test_disable_simulated_benefits_winter_heating.py policyengine_uk/tests/code_health/test_cached_arrays_not_written_in_place.py policyengine_uk/tests/test_capital_gains_projection.py policyengine_uk/tests/test_carried_interest_trading_income.py policyengine_uk/tests/test_residential_property_uprating.py policyengine_uk/tests/code_health/test_household_benefits_in_government_spending.py policyengine_uk/tests/code_health/test_uprating_declarations.py policyengine_uk/tests/code_health/test_parameters_have_references.py policyengine_uk/tests/code_health/test_no_generic_child_adult_flags.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
