#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/contrib/policyengine/employer_ni/employer_ni_fixed_employer_cost_change.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/national_insurance policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/benefits_in_kind policyengine_uk/tests/policy/baseline/household/marginal_tax_rate_wrt_employer_cost.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_look_bits.py policyengine_uk/tests/test_employer_ni_class_1a_incidence.py policyengine_uk/tests/test_ni_secondary_threshold.py policyengine_uk/tests/test_salary_sacrifice_ni_measure_properties.py policyengine_uk/tests/test_direct_modifier_inputs.py policyengine_uk/tests/test_scenario_modifier_inputs.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/code_health/test_cached_arrays_not_written_in_place.py policyengine_uk/tests/code_health/test_no_core_public_api_functions.py policyengine_uk/tests/code_health/test_labour_supply_parameters_are_read.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
