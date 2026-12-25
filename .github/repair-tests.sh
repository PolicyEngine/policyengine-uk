#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction policyengine_uk/tests/policy/baseline/finance/benefit/family/esa_income/esa_income_severe_disability_premium.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/hospital_severe_disability_premium.yaml policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit/guarantee_credit -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pensioner_ctr_named_carers.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_benefit_lists.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_severe_disability_addition_properties.py policyengine_uk/tests/test_severe_disability_premium_properties.py policyengine_uk/tests/test_uc_carer_element_award_properties.py policyengine_uk/tests/test_parameter_metadata.py policyengine_uk/tests/test_economic_assumption_horizon.py policyengine_uk/tests/test_ni_metadata_compat.py policyengine_uk/tests/test_non_dependant_cycle_contracts.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/code_health/test_uprating_declarations.py policyengine_uk/tests/code_health/test_input_variable_definitions.py policyengine_uk/tests/code_health/test_aggregation_lists.py policyengine_uk/tests/code_health/test_formulas_do_not_read_the_clock.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
