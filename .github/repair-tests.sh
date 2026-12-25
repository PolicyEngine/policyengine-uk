#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/jsa_contrib policyengine_uk/tests/policy/baseline/finance/benefit/family/esa_income policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_jsa_and_meals_amounts_after_2026.py policyengine_uk/tests/test_input_dataframe_export.py policyengine_uk/tests/test_benefit_cap_specified_benefits_properties.py policyengine_uk/tests/test_income_support_gate_reads_claimant_or_partner_awards.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_child_maintenance_service_rates.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
