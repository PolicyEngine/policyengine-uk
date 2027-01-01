#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_participation_wage_imputation.py policyengine_uk/tests/test_council_charge_reform_routes.py policyengine_uk/tests/test_director_ni_reforms.py policyengine_uk/tests/test_housing_benefit_reported_capital_properties.py policyengine_uk/tests/test_process_time_reforms.py policyengine_uk/tests/test_reported_legacy_award_screening.py policyengine_uk/tests/test_weighted_baseline.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
