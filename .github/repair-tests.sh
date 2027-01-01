#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_energy_price_cap_parameters.py policyengine_uk/tests/test_lbtt_additional_dwelling_rate.py policyengine_uk/tests/test_lbtt_ltt_lease_rent_properties.py policyengine_uk/tests/test_ltt_lbtt_expected_properties.py policyengine_uk/tests/test_scenario_baseline_parameters.py policyengine_uk/tests/test_sdlt_non_resident_surcharge.py policyengine_uk/tests/test_variable_module_release.py policyengine_uk/tests/test_recalculation_counts.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
