#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/winter_fuel_allowance.yaml policyengine_uk/tests/policy/baseline/gov/treasury/cost_of_living_support/cost_of_living_support_payment.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pensioner_payment_qualifying_week.py policyengine_uk/tests/test_ni_pip_actual_rates.py policyengine_uk/tests/test_pensioner_cost_of_living_payment.py policyengine_uk/tests/test_ni_disability_mitigation.py policyengine_uk/tests/test_ni_pip_loss.py policyengine_uk/tests/test_cost_of_living_payment_properties.py policyengine_uk/tests/test_zz_table.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
