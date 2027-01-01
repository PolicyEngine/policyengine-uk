#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_housing_benefit_credit_bedrooms.py policyengine_uk/tests/test_council_esa_components.py policyengine_uk/tests/test_esa_income_non_dependants_simulation.py policyengine_uk/tests/test_esa_takeup_benchmark.py policyengine_uk/tests/test_housing_benefit_accommodation_take_up_data_built.py policyengine_uk/tests/test_housing_benefit_foster_gap_migration.py policyengine_uk/tests/test_housing_benefit_lha_order_properties.py policyengine_uk/tests/test_housing_benefit_pension_age_properties.py policyengine_uk/tests/test_housing_benefit_segment_masks.py policyengine_uk/tests/test_housing_benefit_wtc_disregard_segments.py policyengine_uk/tests/test_legacy_capital_tariff_properties.py policyengine_uk/tests/test_ni_shared_social_rent.py policyengine_uk/tests/test_uc_qualifying_young_person_legacy_closure.py policyengine_uk/tests/test_recalculation_counts.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
