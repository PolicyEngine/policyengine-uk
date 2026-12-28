#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_housing_benefit_pension_age_cohorts.py policyengine_uk/tests/test_income_concepts_properties.py policyengine_uk/tests/test_isa_income_consumers.py policyengine_uk/tests/test_joint_tenant_shared_non_dependant_properties.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_legacy_miscellaneous_income.py policyengine_uk/tests/test_london_ctr_earnings_disregard.py policyengine_uk/tests/test_main_residence_land_value.py policyengine_uk/tests/test_means_test_income_properties.py policyengine_uk/tests/test_minimum_income_floor_2020.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
