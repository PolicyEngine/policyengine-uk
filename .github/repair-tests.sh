#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_employer_ni_fixed_cost_properties.py policyengine_uk/tests/test_employer_ni_zero_rate_consumers.py policyengine_uk/tests/test_company_car_benefit.py policyengine_uk/tests/test_salary_sacrifice_ni_only.py policyengine_uk/tests/test_salary_sacrifice_ni_measure_properties.py policyengine_uk/tests/test_salary_sacrifice_needs_pay_properties.py policyengine_uk/tests/test_ni_secondary_threshold.py policyengine_uk/tests/test_population_shares.py policyengine_uk/tests/test_capital_gains_response_default.py policyengine_uk/tests/test_bonus_sacrifice_properties.py policyengine_uk/tests/test_corporate_land_value.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
