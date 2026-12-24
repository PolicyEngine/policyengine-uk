#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 policyengine_uk/tests/test_adopted_populations_export.py policyengine_uk/tests/test_trading_allowance_claim_status_data_year.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_population_shares.py policyengine_uk/tests/code_health/test_changelog_fragments.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
