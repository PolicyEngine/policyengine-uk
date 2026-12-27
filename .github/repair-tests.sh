#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_basic_income_means_tests.py policyengine_uk/tests/test_payroll_report_with_other_income.py policyengine_uk/tests/test_scottish_welsh_ctr_income.py policyengine_uk/tests/test_part_2_capital_income_properties.py policyengine_uk/tests/test_council_tax_reduction_tax_deduction_properties.py policyengine_uk/tests/test_london_ctr_earnings_disregard.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_old_national_insurance_paths_unused.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
