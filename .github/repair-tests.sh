#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_hospital_applicant.py policyengine_uk/tests/test_pension_credit_blind_child.py policyengine_uk/tests/test_variable_module_release.py policyengine_uk/tests/code_health/test_input_variable_definitions.py policyengine_uk/tests/test_council_tax_reduction_severe_disability_family.py policyengine_uk/tests/test_carers_allowance_care_charges.py policyengine_uk/tests/test_pension_credit_unclaimed_state_pension.py policyengine_uk/tests/test_council_tax_reduction_pensioner_child_disability_premium_properties.py policyengine_uk/tests/code_health/test_parameters_have_references.py policyengine_uk/tests/test_variable_code_sharing.py policyengine_uk/tests/test_budget_programs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
