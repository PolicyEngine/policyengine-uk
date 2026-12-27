#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_adjusted_net_income_pension_relief.py policyengine_uk/tests/test_capital_gains_response_default.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_council_tax_reduction_carer_income_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_unstated_benefit.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_excise_schedules.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_joint_rent_repair.py policyengine_uk/tests/test_legacy_award_readers_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
