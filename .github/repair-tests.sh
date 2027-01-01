#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_september_repair.py policyengine_uk/tests/test_uc_september_scottish_reduction.py policyengine_uk/tests/test_uc_september_reuse.py policyengine_uk/tests/test_uc_september_student_reduction.py policyengine_uk/tests/test_uc_september_findings.py policyengine_uk/tests/test_uc_september_review.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
