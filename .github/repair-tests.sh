#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/income/income_floor policyengine_uk/tests/policy/baseline/gov/treasury/cost_of_living_support policyengine_uk/tests/policy/baseline/gov/hmrc/tax_free_childcare -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_start_up_and_leave_end.py policyengine_uk/tests/test_temporary_awards.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_child_maintenance_service_rates.py policyengine_uk/tests/test_uc_minimum_income_floor_properties.py policyengine_uk/tests/test_uc_responsible_carer_order.py policyengine_uk/tests/test_uc_work_related_groups_properties.py policyengine_uk/tests/test_working_parent_hours_leave.py policyengine_uk/tests/test_cost_of_living_payment_properties.py policyengine_uk/tests/test_employment_income_tax_paid.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
