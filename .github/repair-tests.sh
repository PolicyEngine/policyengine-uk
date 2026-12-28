#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_fiscal_partition.py policyengine_uk/tests/test_budget_totals_pinned.py policyengine_uk/tests/test_gov_spending_properties.py policyengine_uk/tests/test_program_registry.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_household_benefits_properties.py policyengine_uk/tests/aggregate_impact/test_aggregate_impact_partition.py policyengine_uk/tests/aggregate_impact/test_aggregate_impact_measure.py policyengine_uk/tests/aggregate_impact/test_aggregate_impact_guard.py policyengine_uk/tests/aggregate_impact/test_aggregate_impact_withheld_reasons.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
