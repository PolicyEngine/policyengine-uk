#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_housing_benefit_pension_age_properties.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_joint_tenant_shared_non_dependant_properties.py policyengine_uk/tests/test_lha_published_rates.py policyengine_uk/tests/test_mixed_age_couple_properties.py policyengine_uk/tests/test_non_dependant_deduction_properties.py policyengine_uk/tests/test_payroll_report_with_other_income.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
