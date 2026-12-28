#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_capital_gains_projection.py policyengine_uk/tests/test_ni_disability_mitigation.py policyengine_uk/tests/test_attendance_allowance_conditions.py policyengine_uk/tests/test_wtc_disabled_worker.py policyengine_uk/tests/test_input_dataframe_data_year.py policyengine_uk/tests/test_benefit_cap_lha_scheme_split_properties.py policyengine_uk/tests/test_uc_renter_exemption_properties.py policyengine_uk/tests/test_housing_benefit_family_premium_properties.py policyengine_uk/tests/test_benefit_cap_specified_benefits_properties.py policyengine_uk/tests/test_pension_age_severe_disability_premium_properties.py policyengine_uk/tests/test_council_tax_reduction_severe_disability_family.py policyengine_uk/tests/test_child_disability_payment_exemption.py policyengine_uk/tests/test_move_values.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
