#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/reforms/parametric/abolish_domestic_rates.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/aggregate_impact/test_aggregate_impact_partition.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_domestic_rates_reliefs_properties.py policyengine_uk/tests/test_fiscal_partition.py policyengine_uk/tests/test_domestic_rates_uprating.py policyengine_uk/tests/test_council_tax_benefit_moved_by_reform.py policyengine_uk/tests/test_council_tax_benefit_sources.py policyengine_uk/tests/test_program_registry.py policyengine_uk/tests/test_claims_all_entitled_benefits.py policyengine_uk/tests/test_corporate_receipts_statistics.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
