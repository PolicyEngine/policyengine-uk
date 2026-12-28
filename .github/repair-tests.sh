#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_enhanced_disability_premium_properties.py policyengine_uk/tests/test_deterministic_variables.py policyengine_uk/tests/test_income_support_premiums_and_spells.py policyengine_uk/tests/test_severe_disability_addition_properties.py policyengine_uk/tests/test_benefit_uprating_published.py policyengine_uk/tests/test_input_dataframe_export.py policyengine_uk/tests/test_qualifying_young_person_income_support_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_child_disability_premium_properties.py policyengine_uk/tests/test_severe_disability_afcs_properties.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_council_esa_components.py policyengine_uk/tests/test_ni_pip_actual_rates.py policyengine_uk/tests/test_household_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
