#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_and_dla_minimum_ages.py policyengine_uk/tests/test_carers_allowance_class_1_precision.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_income_support_direct_inputs.py policyengine_uk/tests/test_income_support_spousal_maintenance.py policyengine_uk/tests/test_pension_credit_young_person_income_support.py policyengine_uk/tests/test_scottish_child_payment_baby_bonus.py policyengine_uk/tests/test_scottish_high_value_council_tax_thresholds.py policyengine_uk/tests/test_scottish_top_rate.py policyengine_uk/tests/test_uc_responsible_carer_order.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
