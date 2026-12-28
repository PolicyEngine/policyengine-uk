#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance policyengine_uk/tests/policy/reforms -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_tax_deduction_properties.py policyengine_uk/tests/test_council_tax_reduction_devolved_working_age_properties.py policyengine_uk/tests/test_esa_permitted_work_exact_limit.py policyengine_uk/tests/test_esa_permitted_work_nlw_reforms.py policyengine_uk/tests/test_payroll_report_with_other_income.py policyengine_uk/tests/test_employment_income_tax_paid.py policyengine_uk/tests/test_employment_income_tax_paid_projection.py policyengine_uk/tests/test_uc_earnings_deductions_properties.py policyengine_uk/tests/test_uc_income_tax_properties.py policyengine_uk/tests/test_gift_aid.py policyengine_uk/tests/test_ni_class_2.py policyengine_uk/tests/test_ni_class_2_weeks.py policyengine_uk/tests/test_pension_credit_late_inputs.py policyengine_uk/tests/test_pension_credit_tax_branch_reuse.py policyengine_uk/tests/test_pension_credit_notional_class2.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
