#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_k2b.py::test_cases policyengine_uk/tests/test_foster_children_free_hours.py policyengine_uk/tests/test_childcare_birthday_receiving.py policyengine_uk/tests/test_childcare_birthday_terms.py policyengine_uk/tests/test_childcare_entitlement_floor_properties.py policyengine_uk/tests/test_early_years_school_start.py policyengine_uk/tests/test_extended_childcare_term_share.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
