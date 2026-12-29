#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/income/uc_income_reduction.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/income/uc_student_income.yaml policyengine_uk/tests/policy/baseline/gov/dwp/universal_credit/minimum_income_floor_suspension_months.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/scottish_bands_e_to_h.yaml policyengine_uk/tests/policy/baseline/gov/dwp/income_support_overlaps_by_week.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_minimum_income_floor_2020.py policyengine_uk/tests/test_parental_pay_periods.py policyengine_uk/tests/test_student_income_properties.py policyengine_uk/tests/test_temporary_awards.py policyengine_uk/tests/test_uc_coronavirus_uplift.py policyengine_uk/tests/test_uc_single_claim_properties.py policyengine_uk/tests/test_weekly_overlaps.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
