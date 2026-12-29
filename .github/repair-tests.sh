#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/income/uc_student_income.yaml policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap/benefit_cap_grace_period.yaml policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap/guardians_allowance_part_year.yaml policyengine_uk/tests/policy/baseline/gov/dwp/universal_credit/student_income_benefit_cap_grace_months.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_devolved_working_age.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_student_income.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_working_age_maintenance_wpa.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/ctr_takeup.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/scottish_benefit_cap.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_grace_period.py policyengine_uk/tests/test_guardians_allowance_part_year.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_student_income_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
