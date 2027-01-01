#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_own_disability_points.py policyengine_uk/tests/test_carer_benefits_war_widows_pension.py policyengine_uk/tests/test_carers_allowance_class_1_precision.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_council_tax_reduction_devolved_working_age_properties.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_hospital_carer_order.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_ni_pip_actual_rates.py policyengine_uk/tests/test_pip_points_mixed_people.py policyengine_uk/tests/test_removed_parameter.py policyengine_uk/tests/test_severe_disability_afcs_properties.py policyengine_uk/tests/test_uc_disabled_child_addition_properties.py policyengine_uk/tests/test_war_disablement_pension_basic_rates.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
