#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_g.py policyengine_uk/tests/test_benefit_unit_non_dependant_properties.py policyengine_uk/tests/test_esa_income_non_dependants_simulation.py policyengine_uk/tests/test_uc_non_dep_deduction_dates.py -k 'not draw and not reform' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
