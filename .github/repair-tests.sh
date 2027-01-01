#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_abolish_benefit_cap_scenario.py policyengine_uk/tests/test_benefit_cap_lha_scheme_split_properties.py policyengine_uk/tests/test_benefit_cap_uc_and_hb_properties.py policyengine_uk/tests/test_child_benefit_entered_payer.py policyengine_uk/tests/test_child_benefit_school_leaver_routes_properties.py policyengine_uk/tests/test_disable_simulated_benefits_benefit_cap.py policyengine_uk/tests/test_employer_ni_zero_rate_consumers.py policyengine_uk/tests/test_ni_class_1_age_properties.py policyengine_uk/tests/test_ni_class_4_profits_properties.py policyengine_uk/tests/test_ni_coinciding_thresholds.py policyengine_uk/tests/test_ni_health_and_social_care_levy.py policyengine_uk/tests/test_ni_pip_loss.py policyengine_uk/tests/test_ni_shared_social_rent.py policyengine_uk/tests/test_salary_sacrifice_ni_measure_properties.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
