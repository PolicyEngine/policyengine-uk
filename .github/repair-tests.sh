#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_rebalancing.py policyengine_uk/tests/test_council_tax_band_d_reform_amounts.py policyengine_uk/tests/test_director_ni_reforms.py policyengine_uk/tests/test_parametric_reform_impacts.py policyengine_uk/tests/test_protected_health_element_later_years.py policyengine_uk/tests/test_structural_reform_periods.py policyengine_uk/tests/test_household_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
