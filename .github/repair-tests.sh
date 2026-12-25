#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_v1.py::test_uk_totals policyengine_uk/tests/test_population_shares.py policyengine_uk/tests/test_growth_index_first_year.py policyengine_uk/tests/test_unrelated_household_formulas.py policyengine_uk/tests/test_unrelated_household_inputs.py policyengine_uk/tests/test_unrelated_household_disability_benefits.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
