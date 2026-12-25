#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/code_health policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit policyengine_uk/tests/policy/baseline/finance/benefit/family/legacy_award_readers policyengine_uk/tests/policy/baseline/consumption/rent -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pension_credit_housing_costs_by_clause.py policyengine_uk/tests/test_pension_credit_housing_costs.py policyengine_uk/tests/test_pension_credit_housing_deductions.py policyengine_uk/tests/test_zz_cost.py policyengine_uk/tests/test_parameter_descriptions.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_measurement_branches.py policyengine_uk/tests/test_current_law_reads.py policyengine_uk/tests/test_dwp_published_rates.py policyengine_uk/tests/test_projection_horizon.py policyengine_uk/tests/test_september_cpi_uprating.py policyengine_uk/tests/test_move_values.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
