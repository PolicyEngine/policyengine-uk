#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dfe -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_childcare_critical_worker_income_limit.py policyengine_uk/tests/test_childcare_supplied_amounts.py policyengine_uk/tests/test_childcare_birthday_receiving.py policyengine_uk/tests/test_childcare_birthday_terms.py policyengine_uk/tests/aggregate_impact/test_aggregate_impact_childcare_provenance.py policyengine_uk/tests/test_extended_childcare_term_share.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_supplied_input_tightening.py policyengine_uk/tests/code_health/test_changelog_fragments.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
