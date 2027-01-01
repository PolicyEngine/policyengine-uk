#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_contributory_esa_assessed_award.py policyengine_uk/tests/test_housing_benefit_childcare_properties.py policyengine_uk/tests/test_income_support_spousal_maintenance.py policyengine_uk/tests/test_benefit_cap_uc_and_hb_properties.py policyengine_uk/tests/test_housing_benefit_earnings_disregard_properties.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_benefit_cap_grace_period.py policyengine_uk/tests/test_hb_esa_claims.py policyengine_uk/tests/test_income_support_benefits_counted.py policyengine_uk/tests/test_tax_credits_statutory_pay.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
