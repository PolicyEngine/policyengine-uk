#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal 'policyengine_uk/tests/test_zz_reader_s.py::test_deep[deepscan-IT-0]' 'policyengine_uk/tests/test_zz_reader_s.py::test_deep[deepscan-IT-1]' 'policyengine_uk/tests/test_zz_reader_s.py::test_deep[deepscan-MAITHICBC-0]' 'policyengine_uk/tests/test_zz_reader_s.py::test_deep[deepscan-MAITHICBC-1]' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
