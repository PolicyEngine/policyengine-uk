#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/code_health/test_cached_arrays_not_written_in_place.py policyengine_uk/tests/test_pip_points_mixed_people.py policyengine_uk/tests/test_carer_and_dla_minimum_ages.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_council_tax_reduction_severe_disability_family.py policyengine_uk/tests/test_deterministic_variables.py policyengine_uk/tests/test_direct_modifier_inputs.py policyengine_uk/tests/test_enhanced_disability_premium_properties.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_severe_disability_addition_properties.py policyengine_uk/tests/test_severe_disability_afcs_properties.py policyengine_uk/tests/test_severe_disability_premium_properties.py policyengine_uk/tests/test_uc_disabled_child_addition_properties.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_supplied_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
