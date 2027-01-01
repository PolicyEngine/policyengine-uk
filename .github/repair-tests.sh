#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_and_ctr_pension_age_properties.py policyengine_uk/tests/test_benefit_cap_maternity_allowance_properties.py policyengine_uk/tests/test_benefit_cap_uc_and_hb_properties.py policyengine_uk/tests/test_child_benefit_entered_payer.py policyengine_uk/tests/test_child_benefit_school_leaver_routes_properties.py policyengine_uk/tests/test_foster_childcare_grant.py policyengine_uk/tests/test_household_child_benefit_charge_families.py policyengine_uk/tests/test_housing_benefit_foster_gap_migration.py policyengine_uk/tests/test_recalculation_counts.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
