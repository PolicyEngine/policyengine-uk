#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_esa_components.py policyengine_uk/tests/test_hb_decision_and_spare_bedroom.py policyengine_uk/tests/test_housing_benefit_accommodation_dates_properties.py policyengine_uk/tests/test_housing_benefit_foster_gap_migration.py policyengine_uk/tests/test_housing_benefit_minimum_joint_tenants.py policyengine_uk/tests/test_housing_benefit_segment_masks.py policyengine_uk/tests/test_protected_health_element_later_years.py policyengine_uk/tests/test_uc_health_draw.py policyengine_uk/tests/test_uc_scenario_edits.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
