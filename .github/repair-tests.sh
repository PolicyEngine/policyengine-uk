#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_u1.py policyengine_uk/tests/test_removed_parameter.py policyengine_uk/tests/test_bus_fare_parameters.py policyengine_uk/tests/test_removed_carer_premium_parameter.py policyengine_uk/tests/test_removed_esa_higher_earnings_limit_parameter.py policyengine_uk/tests/test_removed_marriage_allowance_eligible_bands_parameter.py policyengine_uk/tests/test_removed_obr_elasticities_parameter.py policyengine_uk/tests/test_removed_state_pension_age_parameters.py policyengine_uk/tests/test_removed_unread_benefit_disregard_parameters.py policyengine_uk/tests/code_health/test_labour_supply_parameters_are_read.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
