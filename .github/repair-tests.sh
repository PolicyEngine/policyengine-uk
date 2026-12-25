#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_childcare_work_condition_properties.py policyengine_uk/tests/code_health/test_cached_arrays_not_written_in_place.py policyengine_uk/tests/code_health/test_docs_toc.py policyengine_uk/tests/test_northern_ireland_benefit_cap_payment_properties.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/code_health/test_simulation_methods_defined_once.py policyengine_uk/tests/code_health/test_household_income_lists.py policyengine_uk/tests/code_health/test_household_benefits_in_government_spending.py policyengine_uk/tests/test_uc_childcare_charges.py policyengine_uk/tests/code_health/test_aggregation_lists.py policyengine_uk/tests/test_uc_childcare_dates.py policyengine_uk/tests/test_low_earners_pension_payment.py policyengine_uk/tests/test_supplied_input_tightening.py policyengine_uk/tests/test_program_registry.py policyengine_uk/tests/test_pip_activity_descriptors.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
