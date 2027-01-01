#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_childcare_costs_of_much_younger_partner.py policyengine_uk/tests/test_council_tax_reduction_claimant_family_scheme_properties.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_labour_supply_couples.py policyengine_uk/tests/test_supplied_input_tightening.py policyengine_uk/tests/test_uc_claimant_income_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
