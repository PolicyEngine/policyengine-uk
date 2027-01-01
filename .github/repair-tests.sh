#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_contracted_out_ni.py policyengine_uk/tests/test_crossed_national_insurance_thresholds.py policyengine_uk/tests/test_director_ni_reforms.py policyengine_uk/tests/test_employer_ni_fixed_cost_properties.py policyengine_uk/tests/test_ni_class_1_age_properties.py policyengine_uk/tests/test_ni_class_4_maximum.py policyengine_uk/tests/test_ni_class_4_sixteenth_birthday.py policyengine_uk/tests/test_ni_disability_mitigation.py policyengine_uk/tests/test_ni_health_and_social_care_levy.py policyengine_uk/tests/test_ni_pip_actual_rates.py policyengine_uk/tests/test_ni_scale_equivalence.py policyengine_uk/tests/test_ni_tenant_counts.py policyengine_uk/tests/test_salary_sacrifice_ni_only.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
