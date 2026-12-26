#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/code_health/test_old_national_insurance_paths_unused.py policyengine_uk/tests/test_employer_ni_zero_rates.py policyengine_uk/tests/test_fiscal_year_parameters.py policyengine_uk/tests/test_rule_comparison.py policyengine_uk/tests/test_scottish_welsh_ctr_income.py policyengine_uk/tests/test_student_loan_unearned_income.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
