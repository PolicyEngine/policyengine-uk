#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/cash_isa_capital.yaml policyengine_uk/tests/policy/baseline/gov/dwp/lifetime_isa_capital.yaml policyengine_uk/tests/policy/baseline/gov/dwp/person_isa_capital.yaml policyengine_uk/tests/policy/baseline/gov/dwp/universal_credit/lifetime_isa_in_a_reported_total.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_housing_benefit_reported_capital_properties.py policyengine_uk/tests/test_uc_property_capital.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
