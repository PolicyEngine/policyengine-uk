#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/jsa_contrib policyengine_uk/tests/policy/baseline/gov/dwp/bereavement_support_payment policyengine_uk/tests/policy/baseline/finance/benefit/family/esa_income/esa_income_means_test.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_bsp_calculated.py policyengine_uk/tests/test_bsp_dataset_projection.py policyengine_uk/tests/test_employment_income_tax_paid_projection.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_unused_annual_allowance_projection.py policyengine_uk/tests/test_childcare_grant_projection.py policyengine_uk/tests/test_state_pension_dataset_years.py policyengine_uk/tests/test_state_pension_split_type.py policyengine_uk/tests/test_uc_initial_transitional_element.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/code_health/test_docs_toc.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
