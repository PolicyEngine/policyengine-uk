#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_salary_sacrifice_ni_measure_properties.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_esa_permitted_work_nlw_reforms.py policyengine_uk/tests/test_legacy_award_work_properties.py policyengine_uk/tests/test_legacy_means_test_income_from_capital_properties.py policyengine_uk/tests/test_marginal_rates_hold_behavioural_responses.py policyengine_uk/tests/test_ni_full_year_director_years.py policyengine_uk/tests/test_uc_minimum_income_floor_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
