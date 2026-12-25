#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/crj/test_crj_fig.py policyengine_uk/tests/crj/test_crj_probe.py policyengine_uk/tests/crj/test_crj_oracle.py -k 'test_gifts or test_ni_users or small or (2022 and not test_ni) or ((2015 or 2026) and (uel0 or cross or crossadd or pt10m or inc) and test_main) or (2026 and test_steps)' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
