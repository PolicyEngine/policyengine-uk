#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/esa_income/esa_income_means_test.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/part_2_capital_income.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/part_2_capital_income_ni.yaml policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests/miscellaneous_income.yaml policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests/supplied_tax.yaml policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit/part_2_capital_income.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/deductions/payroll_giving.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/reliefs/property_finance_cost_relief.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/part_2_capital_income.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_employment_income_tax_paid.py policyengine_uk/tests/test_legacy_means_test_income_from_capital_properties.py policyengine_uk/tests/test_overseas_property_loss.py policyengine_uk/tests/test_part_2_capital_income_disregard_inputs.py policyengine_uk/tests/test_part_2_capital_income_properties.py policyengine_uk/tests/test_payroll_report_with_other_income.py policyengine_uk/tests/test_pension_credit_tax_branch_reuse.py policyengine_uk/tests/test_scottish_limits_before_2017.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
