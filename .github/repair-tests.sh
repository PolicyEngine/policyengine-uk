#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_household_head_agreement_properties.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_housing_benefit_specified_accommodation_disregard_properties.py policyengine_uk/tests/test_import_obr_forecasts.py policyengine_uk/tests/test_ni_parameter_scales.py policyengine_uk/tests/test_non_dependant_cycle_contracts.py policyengine_uk/tests/test_non_dependant_deduction_properties.py policyengine_uk/tests/test_parameter_descriptions.py policyengine_uk/tests/test_pension_credit_reported_capital_properties.py policyengine_uk/tests/test_property_wealth_components.py policyengine_uk/tests/test_stored_draw_consumers.py policyengine_uk/tests/test_stored_draw_input_source.py policyengine_uk/tests/test_subsample.py policyengine_uk/tests/test_warning_filters.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_old_national_insurance_paths_unused.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
