#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/pip_activity_points.yaml policyengine_uk/tests/policy/baseline/gov/dwp/pip_points.yaml policyengine_uk/tests/policy/baseline/gov/dwp/benefit_rates_2025_26.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland policyengine_uk/tests/policy/baseline/contrib/disability_basic_income/disability_basic_income.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/severe_disability_premium.yaml policyengine_uk/tests/policy/baseline/gov/dwp/enhanced_disability_premium.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/esa_income/esa_income_severe_disability_premium.yaml policyengine_uk/tests/policy/integration/uc_disabled_child_addition.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 policyengine_uk/tests/test_pip_activity_descriptors.py policyengine_uk/tests/test_pip_points_mixed_people.py policyengine_uk/tests/test_supplied_input_tightening.py policyengine_uk/tests/test_stored_draw_consumers.py policyengine_uk/tests/test_stored_draw_input_source.py policyengine_uk/tests/code_health/test_cached_arrays_not_written_in_place.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_deterministic_variables.py policyengine_uk/tests/test_severe_disability_premium_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
