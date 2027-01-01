#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_cost_of_living_payment_properties.py policyengine_uk/tests/test_council_tax_reduction_child_benefit_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_earnings_disregard_properties.py policyengine_uk/tests/test_council_tax_reduction_young_person_properties.py policyengine_uk/tests/test_energy_dataset_projection.py policyengine_uk/tests/test_in_place_uprating_enum_tables.py policyengine_uk/tests/test_projected_band_d.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_scottish_second_adult_rebate_steps.py policyengine_uk/tests/test_student_loan_existing_holder_projection.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
