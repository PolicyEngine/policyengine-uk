#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_crossed_national_insurance_thresholds.py policyengine_uk/tests/test_ni_full_year_director_years.py policyengine_uk/tests/test_carers_allowance_earnings_limit_projection.py policyengine_uk/tests/test_carers_allowance_mixed_earnings_precision.py policyengine_uk/tests/test_contributory_esa_assessed_award.py policyengine_uk/tests/test_director_ni_crossed_limits.py policyengine_uk/tests/test_employee_ni_age_within_year.py policyengine_uk/tests/test_esa_income_means_test.py policyengine_uk/tests/test_esa_income_universal_credit_claim_properties.py policyengine_uk/tests/test_hb_esa_claims.py policyengine_uk/tests/test_removed_esa_higher_earnings_limit_parameter.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
