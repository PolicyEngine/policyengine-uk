#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_i4d.py policyengine_uk/tests/test_zz_reader_i4e.py 'policyengine_uk/tests/test_zz_reader_i4b.py::test_controls[3]' 'policyengine_uk/tests/test_zz_reader_i4b.py::test_controls[7]' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
