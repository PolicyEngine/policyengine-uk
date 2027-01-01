#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_debt_deductions_after_an_edit.py policyengine_uk/tests/test_council_tax_band_d_reform_amounts.py policyengine_uk/tests/test_entered_fractions_by_stored_year.py policyengine_uk/tests/test_labour_supply_response_baseline.py policyengine_uk/tests/test_property_income_rate_reforms.py policyengine_uk/tests/test_scenario_baseline_parameters.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
