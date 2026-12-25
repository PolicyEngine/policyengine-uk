#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_employment_income_tax_paid.py policyengine_uk/tests/test_employment_income_tax_paid_projection.py policyengine_uk/tests/test_payroll_report_with_other_income.py policyengine_uk/tests/test_entity_contract.py policyengine_uk/tests/test_entity_ids.py policyengine_uk/tests/test_childcare_grant_projection.py policyengine_uk/tests/test_unused_annual_allowance_projection.py policyengine_uk/tests/test_child_maintenance_service_rates.py policyengine_uk/tests/test_bsp_dataset_projection.py policyengine_uk/tests/test_jsa_and_meals_amounts_after_2026.py policyengine_uk/tests/test_uc_initial_transitional_element.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
