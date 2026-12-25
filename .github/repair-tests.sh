#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/crj/test_crj_fig.py policyengine_uk/tests/crj/test_crj_probe.py policyengine_uk/tests/crj/test_crj_oracle.py -k 'gifts or users or small or fig or 2023 or 2029' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
