#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pension_credit_earnings_disregard_properties.py policyengine_uk/tests/test_housing_benefit_specified_accommodation_disregard_properties.py policyengine_uk/tests/test_tax_credits_state_pension_step_one_properties.py policyengine_uk/tests/test_esa_income_universal_credit_claim_properties.py policyengine_uk/tests/test_pension_contribution_deduction_rate_properties.py policyengine_uk/tests/test_esa_income_abolition_properties.py policyengine_uk/tests/test_tv_licence_metadata.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
