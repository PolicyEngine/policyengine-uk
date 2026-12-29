#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/allowances/meets_marriage_allowance_income_conditions.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/charges/child_income.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/gift_aid_2015.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/historical_2015_parameters.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_benefit_lists.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_dividend_band_dates.py policyengine_uk/tests/test_exact_income_limits.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_gift_aid_charge.py policyengine_uk/tests/test_income_tax_2015_parameters.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_single_precision.py policyengine_uk/tests/test_starting_rate_relief_at_source.py policyengine_uk/tests/test_student_loan_tax_return.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
