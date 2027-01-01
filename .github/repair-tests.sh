#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_employer_ni_fixed_cost_properties.py policyengine_uk/tests/test_ni_coinciding_thresholds.py policyengine_uk/tests/test_tax_credits_statutory_pay.py policyengine_uk/tests/test_carers_allowance_earnings_limit_properties.py policyengine_uk/tests/test_hospital_carer_order.py policyengine_uk/tests/test_ni_shared_social_rent.py policyengine_uk/tests/test_crossed_national_insurance_thresholds.py policyengine_uk/tests/test_employer_ni_zero_rates.py policyengine_uk/tests/test_ni_class_4_statute.py policyengine_uk/tests/test_statutory_pension_edges.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
