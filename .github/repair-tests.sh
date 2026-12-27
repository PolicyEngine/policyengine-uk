#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_build_hook.py policyengine_uk/tests/test_capital_gains_response_default.py policyengine_uk/tests/test_council_tax_trace.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_cps_supplied_marriage_allowance.py policyengine_uk/tests/test_current_law_reads.py policyengine_uk/tests/test_dataframe_dataset.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_esa_income_non_dependants_simulation.py policyengine_uk/tests/test_esa_income_pension_age_properties.py policyengine_uk/tests/test_excise_quantity_projection.py policyengine_uk/tests/test_excise_schedules.py policyengine_uk/tests/test_fiscal_partition.py policyengine_uk/tests/test_gambling_duty_base_projection.py policyengine_uk/tests/test_household_energy_payment_income_measures.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_parental_pay_carry.py policyengine_uk/tests/test_student_loan_tax_return.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
