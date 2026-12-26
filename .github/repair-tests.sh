#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/household policyengine_uk/tests/policy/baseline/gov/dwp/universal_credit/uc_receiving_education.yaml policyengine_uk/tests/policy/baseline/gov/welsh_government/childcare_offer -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_entity_contract.py policyengine_uk/tests/test_means_test_income_properties.py policyengine_uk/tests/test_current_education_order.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_maintenance_loan_own_pay.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
