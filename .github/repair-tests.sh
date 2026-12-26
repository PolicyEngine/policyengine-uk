#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/isa/lifetime_isa_withdrawal_charge.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_property_purchase_taxed_once.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_dataframe_dataset.py policyengine_uk/tests/test_subsample.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_lifetime_isa_capital.py policyengine_uk/tests/test_isa_accounting.py policyengine_uk/tests/test_property_wealth_components.py policyengine_uk/tests/test_input_dataframe_export.py policyengine_uk/tests/test_later_inputs_reach_grown_years.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
