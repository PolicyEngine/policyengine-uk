#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_category_d_state_pension.py policyengine_uk/tests/test_council_tax_reduction_maintenance_wpa.py policyengine_uk/tests/test_council_tax_reduction_severe_disability_family.py policyengine_uk/tests/test_oxford_council_tax_reduction_universal_credit_properties.py policyengine_uk/tests/test_pension_credit_housing_costs_by_clause.py policyengine_uk/tests/test_pension_credit_unclaimed_state_pension.py policyengine_uk/tests/test_state_pension_components.py policyengine_uk/tests/test_state_pension_split_periods.py policyengine_uk/tests/test_uc_non_dep_pension_credit.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
