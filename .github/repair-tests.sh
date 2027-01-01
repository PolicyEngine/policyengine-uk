#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_participation_wage_imputation.py policyengine_uk/tests/test_council_tax_reduction_uc_deductions_properties.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_labour_supply_couples.py policyengine_uk/tests/test_labour_supply_response_formulas.py policyengine_uk/tests/test_participation_impute_once.py policyengine_uk/tests/test_uc_deduction_flag_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
