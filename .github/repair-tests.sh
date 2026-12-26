#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/tax_free_childcare policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/forgoes_universal_credit_for_tax_free_childcare.yaml policyengine_uk/tests/policy/baseline/gov/dfe/childcare_grant/childcare_grant.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_tax_free_childcare_dates.py policyengine_uk/tests/test_uc_tax_free_childcare_choice.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_parameter_descriptions.py policyengine_uk/tests/test_parameter_metadata.py policyengine_uk/tests/test_program_registry.py policyengine_uk/tests/test_variable_code_sharing.py policyengine_uk/tests/test_variable_module_release.py policyengine_uk/tests/test_variable_units.py policyengine_uk/tests/test_fiscal_year_parameters.py policyengine_uk/tests/test_uc_initial_transitional_element.py policyengine_uk/tests/test_uc_first_reclaim.py policyengine_uk/tests/test_non_dependant_cycle_contracts.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
