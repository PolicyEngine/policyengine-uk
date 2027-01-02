#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_payroll_report_with_other_income.py policyengine_uk/tests/test_uc_earnings_thresholds.py policyengine_uk/tests/test_council_tax_reduction_pensioner_earnings_disregard_properties.py policyengine_uk/tests/test_housing_benefit_childcare_properties.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_student_loan_whole_pence.py policyengine_uk/tests/test_unrelated_household_formulas.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
