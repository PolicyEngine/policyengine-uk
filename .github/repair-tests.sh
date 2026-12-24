#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_savings_credit_eligibility.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_pension_credit_uprating.py policyengine_uk/tests/test_spousal_maintenance_income.py policyengine_uk/tests/test_uc_non_dep_pension_credit.py policyengine_uk/tests/test_current_law_reads.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
